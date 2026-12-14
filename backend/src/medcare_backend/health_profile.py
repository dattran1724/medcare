"""Patient-owned profile and read-only consultation history derived from saved cases."""
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import AwareDatetime, Field, JsonValue, StringConstraints, ValidationError, model_validator

from medcare_backend.auth import require_role
from medical_chatbot.graph.state import IntakeSession
from medical_chatbot.schemas.base import NonEmpty, Schema
from medical_chatbot.schemas.consultation import ConsultationOutput, EvidenceSource
from medical_chatbot.schemas.conversation import Message
from medical_chatbot.schemas.facts import FactField, FactStatus
from medical_chatbot.schemas.clinical_state import WorkflowStatus

ProfileText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
VIETNAM = timezone(timedelta(hours=7))


class HealthInformation(Schema):
    name: NonEmpty = Field(max_length=100)
    birth_date: date | None = None
    sex: Literal["female", "male", "other"] | None = None
    conditions: ProfileText = ""
    allergies: ProfileText = ""
    medications: ProfileText = ""

    @model_validator(mode="after")
    def validate_birth_date(self):
        if self.birth_date and self.birth_date > datetime.now(VIETNAM).date():
            raise ValueError("Ngày sinh không thể ở tương lai.")
        return self


class PatientProfile(HealthInformation):
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=25)] = ""
    revision: int = Field(default=0, ge=0, strict=True)


class PatientProfileView(PatientProfile):
    email: str


class Assessment(Schema):
    message_id: str
    text: str
    recorded_at: AwareDatetime
    sources: list[EvidenceSource] = Field(default_factory=list)


class DoctorReview(Schema):
    doctor_id: str
    confirmed_at: AwareDatetime
    message_id: str | None = None
    excerpt: str | None = None


class VisitFact(Schema):
    field: FactField
    key: str
    value: JsonValue
    status: FactStatus
    message_id: str
    author: Literal["USER", "DOCTOR"]
    recorded_at: AwareDatetime


class HealthVisit(Schema):
    conversation_id: str
    case_id: str
    complaint: str | None
    workflow_status: WorkflowStatus
    activity_at: AwareDatetime | None
    facts: list[VisitFact] = Field(default_factory=list)
    assessment: Assessment | None = None
    doctor_review: DoctorReview | None = None


class HealthHistory(Schema):
    visits: list[HealthVisit]
    total_conversations: int


class DoctorHealthProfile(Schema):
    profile: HealthInformation | None
    recent_visits: list[HealthVisit]


def published_assessment(result: ConsultationOutput, message: Message) -> Assessment | None:
    if (result.purpose == "USER_CONCLUSION" and result.status == "READY_FOR_REVIEW"
            and result.safety_check and result.safety_check.decision == "PASS"
            and result.draft_response and message.role == "AI" and message.content == result.draft_response):
        return Assessment(message_id=message.message_id, text=message.content,
                          recorded_at=message.timestamp, sources=result.rag_sources)
    return None


def record_health_assessment(store, conversation_id, case_id, result, message):
    assessment = published_assessment(result, message)
    if assessment:
        store.put("health_assessments", (conversation_id, case_id), assessment.model_dump(mode="json"))


def _archived_assessment(store, conversation, case_id):
    """Recover an older result only when its posted AI message has an unambiguous case."""
    record = store.get("patient_consultation_replies", (conversation.conversation_id,))
    if record is None:
        record = store.get("consultation_replies", conversation.conversation_id)
    if not record or record.get("status") != "READY_FOR_REVIEW":
        return None
    text = record.get("draft_response")
    matches = [m for m in conversation.messages if text and m.role == "AI" and m.content == text]
    if not matches or any(m.case_ids != [case_id] for m in matches):
        return None
    # Old result schemas may differ. Validate the evidence we actually publish.
    check = record.get("safety_check") or {}
    if record.get("purpose", "USER_CONCLUSION") != "USER_CONCLUSION" or check.get("decision") != "PASS":
        return None
    message = matches[-1]
    try:
        return Assessment(message_id=message.message_id, text=message.content, recorded_at=message.timestamp,
                          sources=record.get("rag_sources", []))
    except ValidationError:
        return None


def _history(store, patient_id, offset, limit, *, completed_only=False):
    ids, total = store.list_owned_conversations(patient_id, offset, limit)
    visits = []
    for cid in ids:
        raw = store.get("sessions", cid)
        if not raw or raw["conversation"]["patient_id"] != patient_id:
            continue
        session = IntakeSession.model_validate(raw)
        conversation = session.conversation
        for case in conversation.clinical_state.cases:
            messages = {m.message_id: m for m in conversation.messages if m.case_ids == [case.case_id]}
            record = store.get("health_assessments", (cid, case.case_id))
            assessment = Assessment.model_validate(record) if record else _archived_assessment(store, conversation, case.case_id)
            if assessment:
                message = messages.get(assessment.message_id)
                if not message or message.role != "AI" or message.content != assessment.text:
                    assessment = None
            review = None
            if case.doctor_handoff:
                handoff = case.doctor_handoff
                # The internal handoff is for continuity of care. Share only a message already sent to the patient.
                public = next((messages[mid] for mid in reversed(handoff.source_message_ids)
                               if mid in messages and messages[mid].role == "DOCTOR"
                               and messages[mid].doctor_id == handoff.doctor_id), None)
                review = DoctorReview(doctor_id=handoff.doctor_id, confirmed_at=handoff.confirmed_at,
                    message_id=public.message_id if public else None,
                    excerpt=(public.content[:1000] + ("…" if len(public.content) > 1000 else "")) if public else None)
            if completed_only and not (assessment or review):
                continue
            facts = []
            if not completed_only:
                for fact in session.facts:
                    message = messages.get(fact.source.message_id)
                    if (fact.target_case_id in (None, case.case_id) and message and message.role in ("USER", "DOCTOR")):
                        facts.append(VisitFact(field=fact.field, key=fact.key, value=fact.value, status=fact.status,
                            message_id=message.message_id, author=message.role, recorded_at=fact.observed_at or message.timestamp))
                facts.sort(key=lambda fact: fact.recorded_at, reverse=True)
            visits.append(HealthVisit(conversation_id=cid, case_id=case.case_id, complaint=case.chief_complaint,
                workflow_status=case.workflow.status, activity_at=max((m.timestamp for m in messages.values()), default=None),
                facts=facts[:12], assessment=assessment, doctor_review=review))
    return HealthHistory(visits=visits, total_conversations=total)


def read_doctor_health_profile(store, patient_id):
    stored = store.get("patient_profiles", (patient_id,))
    profile = HealthInformation(**{key: stored[key] for key in HealthInformation.model_fields}) if stored else None
    history = _history(store, patient_id, 0, 5, completed_only=True)
    return DoctorHealthProfile(profile=profile, recent_visits=history.visits)


def build_health_profile_router(store):
    router = APIRouter(prefix="/health-profile", tags=["Health profile"])

    @router.get("", response_model=PatientProfileView)
    def get_profile(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            account = require_role(store, request, "PATIENT")
            profile = store.get("patient_profiles", (account.id,)) or {"name": account.name}
            return PatientProfileView(email=account.email, **profile)

    @router.put("", response_model=PatientProfileView)
    def save_profile(body: PatientProfile, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            account = require_role(store, request, "PATIENT")
            key = (account.id,)
            current = store.get("patient_profiles", key) or {}
            if body.revision != current.get("revision", 0):
                raise HTTPException(409, "Hồ sơ đã được cập nhật ở nơi khác.")
            profile = body.model_copy(update={"revision": body.revision + 1})
            store.put("patient_profiles", key, profile.model_dump(mode="json"))
            return PatientProfileView(email=account.email, **profile.model_dump())

    @router.get("/history", response_model=HealthHistory)
    def history(request: Request, response: Response, offset: int = Query(0, ge=0),
                limit: int = Query(10, ge=1, le=25)):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            account = require_role(store, request, "PATIENT")
            return _history(store, account.id, offset, limit)

    return router
