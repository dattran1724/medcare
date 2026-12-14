"""Authenticated doctor takeover, messages and reviewed handoff; no model calls."""
from datetime import date, datetime, timezone
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import AwareDatetime, Field

from medcare_backend.auth import require_role
from medcare_backend.health_profile import DoctorHealthProfile, VIETNAM, read_doctor_health_profile
from medical_chatbot.clinical.case_manager import (
    DoctorContext, confirm_doctor_handoff, danger_was_cleared, prepare_doctor_handoff, record_danger_clearance,
)
from medical_chatbot.agents.consultation.evaluator import doctor_summary_fallback
from medical_chatbot.clinical.doctor_notes import HANDOFF_FIELDS, format_doctor_note
from medical_chatbot.graph.state import IntakeSession
from medical_chatbot.schemas.base import NonEmpty, Schema
from medical_chatbot.schemas.clinical_state import DoctorHandoffContent
from medical_chatbot.schemas.consultation import ConsultationInput, ConsultationOutput
from medical_chatbot.schemas.conversation import Message
from medical_chatbot.schemas.outputs import DoctorHandoffDraft
from medical_chatbot.schemas.risk import RiskResult

NotificationStatus = Literal["PENDING", "ACCEPTED", "RESOLVED"]

class PatientBrief(Schema):
    name: str | None = None
    age: int | None = None

    @classmethod
    def from_record(cls, record):
        if not record:
            return cls()
        name, birth_date, age = record
        if birth_date and age is None:
            birth = date.fromisoformat(birth_date)
            today = datetime.now(VIETNAM).date()
            age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
        return cls(name=name, age=age)


class DoctorCaseSummary(ConsultationOutput):
    patient: PatientBrief


class DoctorNotification(Schema):
    conversation_id: NonEmpty
    case_id: NonEmpty
    message_id: NonEmpty
    patient_id: NonEmpty
    reason: Literal["USER_REQUEST", "DANGER", "CLINICAL_REVIEW"]
    status: NotificationStatus
    created_at: AwareDatetime
    doctor_id: NonEmpty | None = None
    accepted_at: AwareDatetime | None = None
    resolved_at: AwareDatetime | None = None
    patient: PatientBrief = Field(default_factory=PatientBrief)


class DoctorNotifications(Schema):
    items: list[DoctorNotification]
    total: int


class DoctorMessage(Schema):
    message_id: NonEmpty
    content: NonEmpty = Field(max_length=10000)


class ConfirmHandoff(Schema):
    draft_id: NonEmpty
    action: Literal["RETURN_TO_AI", "CLEAR_DANGER", "CLOSE_CASE"]
    content: DoctorHandoffContent


class ClearDanger(Schema):
    latest_message_id: NonEmpty | None


def build_doctor_router(store, load_session) -> APIRouter:
    router = APIRouter(prefix="/doctor", tags=["Doctor"])

    def snapshot(session):
        return sha256(session.model_dump_json().encode("utf-8")).hexdigest()

    def authenticate(request, response):
        response.headers["Cache-Control"] = "no-store"
        return DoctorContext(doctor_id=require_role(store, request, "DOCTOR").id)

    def case_for(session, case_id, doctor, *, active=True):
        case = next((c for c in session.conversation.clinical_state.cases if c.case_id == case_id), None)
        if case is None:
            raise HTTPException(404, "Case does not belong to this conversation")
        if active and case.status != "ACTIVE":
            raise HTTPException(409, "Case has been closed")
        if case.active_doctor_id and case.active_doctor_id != doctor.doctor_id:
            raise HTTPException(409, "Case is being handled by another doctor")
        if active and not owns_case(case, doctor):
            raise HTTPException(409, "Accept the case before sending messages or reviewing a handoff")
        return case

    def pending_request(session, case, doctor):
        if case.status != "ACTIVE" or case.response_mode != "AI_ACTIVE" or case.workflow.status != "WAITING_DOCTOR":
            return False
        items, _ = store.list_doctor_notifications(limit=1, status="PENDING",
            conversation_id=session.conversation.conversation_id, case_id=case.case_id, doctor_id=doctor.doctor_id)
        return bool(items)

    def owns_case(case, doctor):
        return case.response_mode == "DOCTOR_ACTIVE" and case.active_doctor_id == doctor.doctor_id

    def reviewed_case(case, doctor):
        return bool(not case.active_doctor_id and case.doctor_handoff
                    and case.doctor_handoff.doctor_id == doctor.doctor_id)

    def scoped_session(session, case):
        conversation = session.conversation
        case_id = case.case_id
        messages = [m for m in conversation.messages if set(m.case_ids) == {case_id}]
        visible_ids = {m.message_id for m in messages}
        if case.doctor_handoff:
            content = {key: format_doctor_note(getattr(case.doctor_handoff, key)) for key in HANDOFF_FIELDS}
            case = case.model_copy(update={"doctor_handoff": case.doctor_handoff.model_copy(update=content)})
        state = conversation.clinical_state.model_copy(update={"cases": [case], "current_case_id": case_id})

        def visible_fact(fact):
            return fact.target_case_id in (None, case_id) and fact.source.message_id in visible_ids

        def visible_risk(risk):
            return risk if risk and all(s.source.message_id in visible_ids for s in risk.signals) else None

        risk = visible_risk(session.risk_by_case.get(case_id))
        latest = (visible_risk(session.latest_risk)
                  if conversation.clinical_state.current_case_id == case_id else None)
        return IntakeSession(
            conversation=conversation.model_copy(update={"messages": messages, "clinical_state": state}),
            facts=[fact for fact in session.facts if visible_fact(fact)],
            conflicts=[c for c in session.conflicts if visible_fact(c.proposed)
                       and (c.answer_source is None or c.answer_source.message_id in visible_ids)],
            risk_by_case={case_id: risk} if risk else {},
            latest_risk=latest,
            doctor_summary_mode=session.doctor_summary_mode,
        )

    def save_session(session):
        session.pending_question = session.pending_question_for = None
        session.pending_question_risk = session.pending_question_case = None
        session.question_attempts = 0
        session.doctor_summary_mode = any(
            c.response_mode == "DOCTOR_ACTIVE" or c.workflow.status == "WAITING_DOCTOR"
            or c.risk_assessment.level == "DANGEROUS" for c in session.conversation.clinical_state.cases)
        checked = IntakeSession.model_validate(session.model_dump())
        cid = session.conversation.conversation_id
        store.put("sessions", cid, checked.model_dump(mode="json"))
        store.put("doctor_summary_flags", cid, checked.doctor_summary_mode)
        return checked

    def update_notifications(cid, case_id, doctor, *, resolved=False):
        notices, _ = store.list_doctor_notifications(limit=None, conversation_id=cid, case_id=case_id)
        for notice in notices:
            key = (cid, case_id, notice["message_id"])
            current = store.get("doctor_notifications", key)
            if current["status"] == "RESOLVED":
                continue
            if not resolved and current["status"] == "ACCEPTED":
                continue
            current.update(status="RESOLVED" if resolved else "ACCEPTED", doctor_id=doctor.doctor_id)
            current["resolved_at" if resolved else "accepted_at"] = datetime.now(timezone.utc).isoformat()
            store.put("doctor_notifications", key, current)

    @router.get("/notifications", response_model=DoctorNotifications)
    def notifications(request: Request, response: Response,
                      status: NotificationStatus | None = "PENDING",
                      conversation_id: str | None = None,
                      offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
        with store.transaction():
            doctor = authenticate(request, response)
            items, total = store.list_doctor_notifications(offset, limit, status=status,
                conversation_id=conversation_id, doctor_id=doctor.doctor_id, pending_cases=status == "PENDING")
            briefs = store.patient_briefs({item["conversation_id"] for item in items})
            return DoctorNotifications(items=[dict(item, patient=PatientBrief.from_record(briefs.get(item["conversation_id"])))
                                              for item in items], total=total)

    @router.get("/conversations/{conversation_id}", response_model=IntakeSession)
    def conversation(conversation_id: str, request: Request, response: Response, case_id: str | None = None):
        with store.transaction():
            doctor = authenticate(request, response)
            session = load_session(conversation_id)
            state = session.conversation.clinical_state
            cases = sorted(state.cases, key=lambda case: case.case_id != state.current_case_id)
            for case in cases:
                if (case_id is None or case.case_id == case_id) and (owns_case(case, doctor) or reviewed_case(case, doctor)):
                    return scoped_session(session, case)
            raise HTTPException(404, "Case is not available to this doctor")

    path = "/conversations/{conversation_id}/cases/{case_id}"

    def clear_case_risk(session, case):
        case_id = case.case_id
        history = {m.message_id: m for m in session.conversation.messages}
        session.risk_by_case.pop(case_id, None)
        if danger_was_cleared(session.unbound_risk, case, history, require_case_tag=True):
            session.unbound_risk = None
        latest = session.latest_risk
        if latest and (danger_was_cleared(latest, case, history, require_case_tag=True)
                       or (session.conversation.clinical_state.current_case_id == case_id
                           and latest.result != "DANGEROUS")):
            latest = None
        remaining = [*session.risk_by_case.values(), session.unbound_risk, latest]
        session.latest_risk = max((r for r in remaining if r and r.result == "DANGEROUS"),
            key=lambda r: r.emergency, default=latest or RiskResult(assessment_source="DOCTOR"))

    @router.post(path + "/clear-danger", response_model=IntakeSession)
    def clear_danger(conversation_id: str, case_id: str, body: ClearDanger, request: Request, response: Response):
        with store.transaction():
            doctor = authenticate(request, response)
            session = load_session(conversation_id)
            case = case_for(session, case_id, doctor)
            last = next((m for m in reversed(session.conversation.messages) if m.case_ids == [case_id]), None)
            if body.latest_message_id != (last.message_id if last else None):
                raise HTTPException(409, "Ca có tin nhắn mới. Hãy xem lại trước khi tắt cảnh báo.")
            if case.risk_assessment.level != "DANGEROUS":
                return scoped_session(session, case)
            record_danger_clearance(case, doctor, datetime.now(timezone.utc))
            clear_case_risk(session, case)
            update_notifications(conversation_id, case_id, doctor)
            return scoped_session(save_session(session), case)

    @router.get(path + "/health-profile", response_model=DoctorHealthProfile)
    def health_profile(conversation_id: str, case_id: str, request: Request, response: Response):
        with store.transaction():
            doctor = authenticate(request, response)
            session = load_session(conversation_id)
            if not any(c.case_id == case_id and c.status == "ACTIVE" and owns_case(c, doctor)
                       for c in session.conversation.clinical_state.cases):
                raise HTTPException(404, "Health profile is unavailable for this case")
            patient_id = session.conversation.patient_id
            if store.get("conversation_owners", (conversation_id,)) != patient_id:
                raise HTTPException(404, "Health profile is unavailable for this case")
            return read_doctor_health_profile(store, patient_id)

    def summarize(session, case):
        scoped = scoped_session(session, case)
        context = scoped.conversation
        risk = scoped.risk_by_case.get(case.case_id) or scoped.latest_risk
        return doctor_summary_fallback(ConsultationInput(
            conversation=context, clinical_state=context.clinical_state,
            facts=scoped.facts, conflicts=scoped.conflicts, risk=risk or RiskResult(),
            purpose="DOCTOR_SUMMARY"), include_previous_handoff=False)

    @router.get(path + "/summary", response_model=DoctorCaseSummary)
    def summary(conversation_id: str, case_id: str, request: Request, response: Response):
        with store.transaction():
            doctor = authenticate(request, response)
            session = load_session(conversation_id)
            case = case_for(session, case_id, doctor, active=False)
            if not (owns_case(case, doctor) or reviewed_case(case, doctor) or pending_request(session, case, doctor)):
                raise HTTPException(404, "Case is not available for doctor review")
            brief = store.patient_briefs({conversation_id}).get(conversation_id)
            return DoctorCaseSummary(**summarize(session, case).model_dump(), patient=PatientBrief.from_record(brief))

    @router.post(path + "/accept", response_model=IntakeSession)
    def accept(conversation_id: str, case_id: str, request: Request, response: Response):
        with store.transaction():
            doctor = authenticate(request, response)
            session = load_session(conversation_id)
            case = case_for(session, case_id, doctor, active=False)
            if owns_case(case, doctor):
                update_notifications(conversation_id, case_id, doctor)
                return scoped_session(session, case)
            if not (pending_request(session, case, doctor) or (case.status == "RESOLVED" and reviewed_case(case, doctor))):
                raise HTTPException(404, "Case is not available for takeover")
            state = session.conversation.clinical_state
            if any(other.case_id != case_id and other.response_mode == "DOCTOR_ACTIVE" for other in state.cases):
                raise HTTPException(409, "Another case in this conversation is being handled")
            state.current_case_id = case_id
            case.response_mode, case.active_doctor_id = "DOCTOR_ACTIVE", doctor.doctor_id
            case.status = "ACTIVE"  # A doctor may explicitly reopen a closed case.
            case.workflow.status, case.workflow.next_action = "CONSULTING", None
            session.conversation.messages.append(Message(
                message_id=f"takeover_{uuid4().hex}", role="SYSTEM", case_ids=[case_id],
                content="Bác sĩ đã tiếp nhận cuộc trò chuyện.", timestamp=datetime.now(timezone.utc)))
            update_notifications(conversation_id, case_id, doctor)
            return scoped_session(save_session(session), case)

    @router.post(path + "/messages", response_model=Message)
    def send(conversation_id: str, case_id: str, body: DoctorMessage, request: Request, response: Response):
        with store.transaction():
            doctor = authenticate(request, response)
            session = load_session(conversation_id)
            case_for(session, case_id, doctor)
            existing = next((m for m in session.conversation.messages if m.message_id == body.message_id), None)
            if existing:
                if (existing.role, existing.doctor_id, existing.case_ids, existing.content) != (
                        "DOCTOR", doctor.doctor_id, [case_id], body.content):
                    raise HTTPException(409, "Message ID reused with different content, case or author")
                return existing
            message = Message(message_id=body.message_id, role="DOCTOR", doctor_id=doctor.doctor_id,
                content=body.content, timestamp=datetime.now(timezone.utc), case_ids=[case_id])
            session.conversation.messages.append(message)
            save_session(session)
            return message

    @router.post(path + "/handoff-draft", response_model=DoctorHandoffDraft)
    def draft(conversation_id: str, case_id: str, request: Request, response: Response):
        with store.transaction():
            doctor = authenticate(request, response)
            session = load_session(conversation_id)
            case = case_for(session, case_id, doctor)
            scoped = scoped_session(session, case)
            try:
                # Review only the authorized case; record the full snapshot for conflict detection.
                review = prepare_doctor_handoff(scoped.conversation, case_id, doctor)
            except ValueError as error:
                raise HTTPException(409, str(error)) from None
            # Include saved findings and doctor messages without generating medical advice.
            review.content.summary = summarize(session, case).summary
            review.snapshot = sha256(session.conversation.model_dump_json().encode("utf-8")).hexdigest()
            store.put("doctor_handoff_drafts", (conversation_id, review.draft_id), {
                "draft": review.model_dump(mode="json"), "session_snapshot": snapshot(session), "confirmed_at": None})
            return review

    @router.post(path + "/handoff", response_model=IntakeSession)
    def handoff(conversation_id: str, case_id: str, body: ConfirmHandoff, request: Request, response: Response):
        with store.transaction():
            doctor = authenticate(request, response)
            session = load_session(conversation_id)
            key = (conversation_id, body.draft_id)
            saved = store.get("doctor_handoff_drafts", key)
            if saved is None:
                raise HTTPException(404, "Handoff draft not found")
            stored_draft = saved["draft"]
            if stored_draft["doctor_id"] != doctor.doctor_id:
                raise HTTPException(403, "Draft belongs to another doctor")
            if stored_draft["case_id"] != case_id or saved["confirmed_at"]:
                raise HTTPException(409, "Draft belongs to another case or has already been confirmed")
            case_for(session, case_id, doctor)
            if saved["session_snapshot"] != snapshot(session):
                raise HTTPException(409, "Session changed; refresh the draft and review the new data")
            review = DoctorHandoffDraft.model_validate(stored_draft)
            now = datetime.now(timezone.utc)
            try:
                session.conversation = confirm_doctor_handoff(
                    session.conversation, review, body.content, doctor, action=body.action, confirmed_at=now)
            except PermissionError as error:
                raise HTTPException(403, str(error)) from None
            except ValueError as error:
                raise HTTPException(409, str(error)) from None
            if body.action == "CLEAR_DANGER":
                case = next(c for c in session.conversation.clinical_state.cases if c.case_id == case_id)
                clear_case_risk(session, case)
            store.put("doctor_handoff_drafts", key, {**saved, "confirmed_at": now.isoformat()})
            update_notifications(conversation_id, case_id, doctor, resolved=True)
            saved_session = save_session(session)
            case = next(c for c in saved_session.conversation.clinical_state.cases if c.case_id == case_id)
            return scoped_session(saved_session, case)

    return router
