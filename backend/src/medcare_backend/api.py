"""Conversation API with authenticated patient ownership and a separate doctor view."""
from datetime import datetime, timezone
from contextlib import asynccontextmanager
import os
import sqlite3
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import Field, ValidationError
from medical_chatbot.schemas.base import NonEmpty, Schema
from medical_chatbot.schemas.conversation import Conversation, Message
from medical_chatbot.agents.intake.graph import IntakeSession, TurnResult, build_intake_graph, run_turn, retry_question
from medical_chatbot.agents.consultation.graph import run_consultation
from medical_chatbot.agents.consultation.evaluator import doctor_summary_fallback
from medical_chatbot.agents.safety import check_consultation
from medical_chatbot.agents.intake.question_generator import generate_question
from medical_chatbot.requirements.engine import CORE_FIELDS, evaluate_requirements, mark_question_sent, make_question_message
from medical_chatbot.rag import IntakeRag, extract_search_keywords, generate_search_query
from medical_chatbot.schemas.consultation import ConsultationInput, ConsultationOutput
from medical_chatbot.schemas.risk import RiskResult, processing_error
from medical_chatbot.schemas.safety import SafetyCheckResult
from medcare_backend.storage import create_store, StorageError, StorageConflict
from medcare_backend.auth import build_auth_router, require_role
from medcare_backend.admin_api import build_admin_router
from medcare_backend.doctor_api import build_doctor_router
from medcare_backend.health_profile import build_health_profile_router, record_health_assessment
from medcare_backend.clinic_api import build_clinic_router
from medcare_backend.research_api import build_research_router


class SendMessage(Schema):
    message_id: NonEmpty
    content: NonEmpty = Field(max_length=10000)


class RetryMessage(Schema):
    retry_id: NonEmpty


def _patient_view(session: IntakeSession) -> IntakeSession:
    view = session.model_copy(deep=True)
    states = [view.conversation.clinical_state]
    if view.pending_question:
        states.append(view.pending_question.state)
    for state in states:
        for case in state.cases:
            case.doctor_handoff = None
            case.danger_clearance = None
    return view


def _patient_turn(result: TurnResult) -> TurnResult:
    return result.model_copy(update={"session": _patient_view(result.session)})


def create_app(graph=None, *, database_path: str | None = None, storage=None) -> FastAPI:
    store = storage if storage is not None else create_store(database_path)

    @asynccontextmanager
    async def lifespan(app):
        try:
            if hasattr(store, "initialize"):
                store.initialize()
            yield
        finally:
            store.close()

    app = FastAPI(title="MedCare Agent 1 - local testing", version="0.1.0", lifespan=lifespan)
    app.include_router(build_auth_router(store))
    workflow = graph if graph is not None else build_intake_graph()

    @app.exception_handler(sqlite3.DatabaseError)
    @app.exception_handler(ValidationError)
    @app.exception_handler(StorageError)
    async def storage_error(request, error):
        return JSONResponse(status_code=503, content={"detail": "Stored session unavailable or storage is busy"})

    @app.exception_handler(StorageConflict)
    async def concurrent_update(request, error):
        return JSONResponse(status_code=409, content={"detail": "Session changed during processing; reload before retrying"})

    def load_session(conversation_id):
        data = store.get("sessions", conversation_id)
        if data is None:
            raise HTTPException(404, "Conversation not found")
        return IntakeSession.model_validate(data)

    def require_owner(request: Request, conversation_id: str):
        patient = require_role(store, request, "PATIENT")
        if store.get("conversation_owners", (conversation_id,)) != patient.id:
            raise HTTPException(404, "Conversation not found")

    app.include_router(build_doctor_router(store, load_session))
    app.include_router(build_admin_router(store, load_session))
    app.include_router(build_health_profile_router(store))
    app.include_router(build_clinic_router(store))
    app.include_router(build_research_router(store))

    def waiting_for_doctor(session: IntakeSession, case_id: str | None = None) -> bool:
        return any(case.workflow.status == "WAITING_DOCTOR"
                   and (case_id is None or case.case_id == case_id)
                   for case in session.conversation.clinical_state.cases)

    def notify_doctor(conversation, case_id, message_id, reason, *, doctor_id=None):
        key = (conversation.conversation_id, case_id, message_id)
        # Retries must not turn a previously accepted request back into a pending one.
        if store.get("doctor_notifications", key) is not None:
            return
        store.put("doctor_notifications", key, {
            "conversation_id": conversation.conversation_id,
            "case_id": case_id,
            "message_id": message_id,
            "patient_id": conversation.patient_id,
            "reason": reason,
            "status": "PENDING",
            "doctor_id": doctor_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    def save_result(conversation_id, key, content, result, previous=None):
        conversation = result.session.conversation
        message = next((m for m in conversation.messages if m.message_id == key[1]), None)
        case_id = message.case_ids[-1] if message and message.case_ids else None
        case = next((c for c in conversation.clinical_state.cases if c.case_id == case_id), None)
        old_case = next((c for c in previous.conversation.clinical_state.cases
                         if c.case_id == case_id), None) if previous else None
        handoff = result.output.next_action in {"HANDOFF_DOCTOR", "EMERGENCY"}
        new_danger = bool(case and case.risk_assessment.level == "DANGEROUS"
                          and (old_case is None or old_case.risk_assessment.level != "DANGEROUS"
                               or (case.risk_assessment.requires_emergency_care
                                   and not old_case.risk_assessment.requires_emergency_care)))
        if case and (handoff or new_danger):
            if case.response_mode != "DOCTOR_ACTIVE":
                case.workflow.status = "WAITING_DOCTOR"
                case.workflow.next_action = result.output.next_action if handoff else "HANDOFF_DOCTOR"
            already_requested = old_case and (
                old_case.workflow.status == "WAITING_DOCTOR" or old_case.response_mode == "DOCTOR_ACTIVE")
            if new_danger or not already_requested:
                notify_doctor(conversation, case_id, key[1],
                              "DANGER" if result.output.risk.result == "DANGEROUS" else "USER_REQUEST",
                              doctor_id=case.active_doctor_id)
        waiting_before = waiting_for_doctor(previous) if previous else False
        waiting_after = waiting_for_doctor(result.session)
        if (handoff
                or waiting_before or waiting_after
                or any(c.response_mode == "DOCTOR_ACTIVE" for c in result.session.conversation.clinical_state.cases)):
            result.session.doctor_summary_mode = True
            store.put("doctor_summary_flags", conversation_id, True)
        else:
            # A doctor resolution is authoritative. Do not carry the old
            # summary mode into a new AI-active turn.
            result.session.doctor_summary_mode = False
            store.put("doctor_summary_flags", conversation_id, False)
        store.put("replies", key, {"content": content, "result": result.model_dump(mode="json")})
        store.put("sessions", conversation_id, result.session.model_dump(mode="json"))

    @app.get("/health")
    def health():
        return {"status": "ok", "storage": store.backend, "clinical_validation": False,
                "rag": True, "rag_backend": "atlas",
                "rag_corpus_configured": bool(os.getenv("MONGODB_URI")),
                "agent_2": True, "agent_3": True}

    @app.post("/conversations", response_model=IntakeSession, status_code=201)
    def create(request: Request):
        with store.transaction():
            patient = require_role(store, request, "PATIENT")
            conversation = Conversation(conversation_id=f"conv_{uuid4().hex}", patient_id=patient.id)
            session = IntakeSession(conversation=conversation)
            store.put("conversation_owners", (conversation.conversation_id,), patient.id)
            store.put("sessions", conversation.conversation_id, session.model_dump(mode="json"))
        return session

    @app.get("/conversations")
    def conversations(request: Request, response: Response, offset: int = Query(0, ge=0),
                      limit: int = Query(20, ge=1, le=50)):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            patient = require_role(store, request, "PATIENT")
            ids, total = store.list_owned_conversations(patient.id, offset, limit)
            items = []
            for cid in ids:
                conversation = load_session(cid).conversation
                if conversation.patient_id == patient.id:
                    title = next((m.content for m in conversation.messages if m.role == "USER"), "Hội thoại mới")
                    items.append({"id": cid, "title": title[:60]})
            return {"items": items, "total": total}

    @app.get("/conversations/{conversation_id}", response_model=IntakeSession)
    def read(conversation_id: str, request: Request):
        with store.transaction():
            require_owner(request, conversation_id)
            return _patient_view(load_session(conversation_id))

    @app.post("/conversations/{conversation_id}/messages", response_model=TurnResult)
    def send(conversation_id: str, body: SendMessage, request: Request):
        with store.transaction():
            require_owner(request, conversation_id)
            current = load_session(conversation_id)
            key = (conversation_id, body.message_id)
            cached = store.get("replies", key)
            if cached is not None:
                if cached["content"] != body.content:
                    raise HTTPException(409, "Message ID reused with different content")
                return _patient_turn(TurnResult.model_validate(cached["result"]))
            if any(m.message_id == body.message_id for m in current.conversation.messages):
                raise HTTPException(409, "Message ID already belongs to another message")
            message = Message(message_id=body.message_id, role="USER", content=body.content,
                              timestamp=datetime.now(timezone.utc))
            try:
                result = run_turn(workflow, current, message)
            except Exception:
                # Do not expose request payloads, model exceptions or secrets.
                raise HTTPException(503, "Agent processing failed; state was not committed") from None
            save_result(conversation_id, key, body.content, result, current)
            if result.processing_errors:
                store.put("before_turns", key, current.model_dump(mode="json"))
            return _patient_turn(result)

    @app.post("/conversations/{conversation_id}/consultation", response_model=ConsultationOutput)
    def consultation(conversation_id: str, request: Request):
        """Run Agent 2 on the persisted Agent 1 state using Atlas RAG."""
        with store.transaction():
            require_owner(request, conversation_id)
            session = load_session(conversation_id)
            case_id = session.conversation.clinical_state.current_case_id
            risk = ((session.risk_by_case.get(case_id) if case_id else None)
                    or session.unbound_risk or session.latest_risk)
            case = next((item for item in session.conversation.clinical_state.cases
                         if item.case_id == case_id), None)
            doctor_active = bool(case and case.response_mode == "DOCTOR_ACTIVE")
            doctor_waiting = waiting_for_doctor(session, case_id)
            # Derive the audience from the current clinical state. Persisted
            # flags are only compatibility metadata and must not override an
            # explicit doctor return to AI.
            purpose = ("DOCTOR_SUMMARY" if doctor_waiting or doctor_active
                       or (risk and risk.result == "DANGEROUS")
                       or (case and case.risk_assessment.level == "DANGEROUS")
                       else "USER_CONCLUSION")
            if purpose == "USER_CONCLUSION" and session.doctor_summary_mode:
                session.doctor_summary_mode = False
                store.put("doctor_summary_flags", conversation_id, False)
            data = ConsultationInput(
                conversation=session.conversation,
                clinical_state=session.conversation.clinical_state,
                facts=session.facts,
                conflicts=session.conflicts,
                risk=risk or RiskResult(),
                purpose=purpose,
            )
            result = run_consultation(data, rag_service=IntakeRag(
                allow_web_search=True, keyword_fn=extract_search_keywords,
                query_fn=generate_search_query))
            if result.status == "FAILED" and purpose == "DOCTOR_SUMMARY":
                failed_error = result.error
                result = doctor_summary_fallback(data)
                result.error = failed_error
            if result.status == "READY_FOR_REVIEW" and purpose == "USER_CONCLUSION":
                result.safety_check = check_consultation(data, result)
                if result.safety_check.decision == "FAIL":
                    notice = "Cần bác sĩ xem xét trước khi đưa ra kết luận."
                    result = ConsultationOutput(status="HANDOFF_DOCTOR", doctor_handoff=True,
                        summary=notice, doctor_reason=notice,
                        safety_check=SafetyCheckResult(decision="FAIL", reason=notice, requires_doctor=True))
            if purpose == "DOCTOR_SUMMARY" and case_id:
                store.put("doctor_summaries", (conversation_id, case_id),
                          result.model_dump(mode="json"))
            patient_question = None
            if case:
                if result.status == "NEED_MORE_INFO":
                    intake = evaluate_requirements(
                        session.conversation.clinical_state, facts=session.facts,
                        conflicts=session.conflicts, risk=risk,
                        additional=[item for item in result.requirements
                                    if item.key not in CORE_FIELDS])
                    # Agent 2's requirements are the next questions, not just
                    # metadata in its response. Keep them in the case and ask
                    # those exact items before falling back to core intake.
                    state_case = next((item for item in intake.state.cases if item.case_id == case_id), None)
                    state_requirements = state_case.missing_information if state_case else []
                    selected = []
                    for item in result.requirements:
                        current = next((candidate for candidate in state_requirements
                                        if candidate.key == item.key), None)
                        if current is not None:
                            selected.append(current.model_copy(deep=True))
                    intake.selected = selected
                    try:
                        question = generate_question(
                            intake, history=session.conversation.messages,
                            conflicts=session.conflicts)
                    except Exception as error:
                        # Keep the approved questions for retry, without recording
                        # an AI message or treating a provider failure as a referral.
                        session.conversation.clinical_state = intake.state
                        result = result.model_copy(update={
                            "status": "FAILED", "draft_response": None,
                            "summary": "Chưa tạo được câu hỏi bổ sung. Vui lòng thử lại.",
                            "error": processing_error("question", error),
                        })
                        question = None
                    if question:
                        sent = mark_question_sent(intake, question)
                        if purpose == "DOCTOR_SUMMARY":
                            sent_case = next((item for item in sent.state.cases
                                              if item.case_id == case_id), None)
                            if sent_case:
                                sent_case.workflow.status = "WAITING_DOCTOR"
                                sent_case.workflow.next_action = "HANDOFF_DOCTOR"
                        session.conversation.clinical_state = sent.state
                        session.conversation.messages.append(make_question_message(
                            sent, question, message_id=f"ai_{uuid4().hex}",
                            timestamp=datetime.now(timezone.utc)))
                        result.draft_response = question
                        patient_question = question
                        result.requirements = next(
                            (c.missing_information for c in sent.state.cases
                             if c.case_id == case_id), [])
                elif result.status == "HANDOFF_DOCTOR" and purpose == "USER_CONCLUSION":
                    case.workflow.status = "WAITING_DOCTOR"
                    case.workflow.next_action = "HANDOFF_DOCTOR"
                    if not doctor_waiting and not doctor_active:
                        latest_user = next((m for m in reversed(session.conversation.messages) if m.role == "USER"), None)
                        if latest_user:
                            notify_doctor(session.conversation, case_id, latest_user.message_id,
                                "DANGER" if risk and risk.result == "DANGEROUS" else "CLINICAL_REVIEW")
                elif result.status == "READY_FOR_REVIEW" and purpose == "USER_CONCLUSION":
                    case.workflow.status = "COMPLETED"
                    case.workflow.next_action = None
            if purpose == "DOCTOR_SUMMARY" and case and (doctor_waiting or doctor_active):
                # Requirement questions may replace the clinical state; keep
                # the handoff mode active until a doctor explicitly resolves it.
                current_case = next((item for item in session.conversation.clinical_state.cases
                                     if item.case_id == case_id), None)
                if current_case:
                    current_case.workflow.status = "CONSULTING" if doctor_active else "WAITING_DOCTOR"
                    current_case.workflow.next_action = None if doctor_active else "HANDOFF_DOCTOR"
            if (result.draft_response and result.status != "NEED_MORE_INFO"
                    and purpose == "USER_CONCLUSION"):
                message = Message(
                    message_id=f"ai_{uuid4().hex}", role="AI", content=result.draft_response,
                    timestamp=datetime.now(timezone.utc),
                    case_ids=[case_id] if case_id else [])
                session.conversation.messages.append(message)
                if case_id:
                    record_health_assessment(store, conversation_id, case_id, result, message)
            store.put("sessions", conversation_id, session.model_dump(mode="json"))
            if purpose == "DOCTOR_SUMMARY":
                if result.status == "NEED_MORE_INFO":
                    result = ConsultationOutput(status="NEED_MORE_INFO", purpose=purpose,
                        summary="Cần bổ sung thông tin cho bác sĩ.", draft_response=patient_question)
                elif result.status == "FAILED":
                    result = ConsultationOutput(status="FAILED", purpose=purpose,
                        summary="Chưa tạo được câu hỏi bổ sung. Vui lòng thử lại.", error=result.error)
                else:
                    result = ConsultationOutput(status="HANDOFF_DOCTOR", purpose=purpose,
                        doctor_handoff=True, summary="Phần đánh giá này được dành cho bác sĩ.")
            store.put("consultation_replies", conversation_id, result.model_dump(mode="json"))
            if purpose == "USER_CONCLUSION":
                store.put("patient_consultation_replies", (conversation_id,), result.model_dump(mode="json"))
            return result

    @app.get("/conversations/{conversation_id}/messages", response_model=list[Message])
    def history(conversation_id: str, request: Request, offset: int = Query(0, ge=0),
                limit: int = Query(50, ge=1, le=200)):
        """Read persisted messages in conversation order, including doctor and AI messages."""
        with store.transaction():
            require_owner(request, conversation_id)
            if hasattr(store, "history"):
                messages = store.history(conversation_id, offset, limit)
                if messages is None:
                    raise HTTPException(404, "Conversation not found")
                return [Message.model_validate(message) for message in messages]
            session = load_session(conversation_id)
            return session.conversation.messages[offset:offset + limit]

    @app.post("/conversations/{conversation_id}/messages/{message_id}/retry", response_model=TurnResult)
    def retry(conversation_id: str, message_id: str, body: RetryMessage, request: Request):
        with store.transaction():
            require_owner(request, conversation_id)
            key = (conversation_id, message_id)
            retry_key = (*key, body.retry_id)
            current = load_session(conversation_id)
            original_reply = store.get("replies", key)
            if original_reply is None:
                raise HTTPException(404, "Conversation or message not found")
            cached = store.get("retry_replies", retry_key)
            if cached is not None:
                return _patient_turn(TurnResult.model_validate(cached))
            previous = TurnResult.model_validate(original_reply["result"])
            attempts = store.get("retry_counts", key, 0)
            if (attempts >= 2 or current != previous.session
                    or not previous.processing_errors or previous.output.risk.result == "DANGEROUS"
                    or previous.output.next_action in {"ASK_MORE", "PASS_TO_AGENT_2", "HANDOFF_DOCTOR"}):
                raise HTTPException(409, "Retry unavailable: state changed, no retryable error, danger or attempt limit")
            try:
                if current.pending_question_for == message_id:
                    result = retry_question(current, message_id,
                        question_json=getattr(workflow, "question_provider", None))
                    result.rag = previous.rag
                    result.rag_skip_reason = previous.rag_skip_reason
                else:
                    original = next(m for m in current.conversation.messages if m.message_id == message_id)
                    # Case tags were assigned after the original request. Replay
                    # raw input against the pre-turn state, where a new case may
                    # not exist yet (HTTP input never accepts client case tags).
                    before = IntakeSession.model_validate(store.get("before_turns", key))
                    result = run_turn(workflow, before, original.model_copy(update={"case_ids": []}))
            except ValueError:
                raise HTTPException(409, "Retry no longer matches the conversation state") from None
            except Exception:
                raise HTTPException(503, "Retry failed; state was not committed") from None
            save_result(conversation_id, key, original_reply["content"], result, current)
            store.put("retry_replies", retry_key, result.model_dump(mode="json"))
            store.put("retry_counts", key, attempts + 1)
            return _patient_turn(result)

    return app


app = create_app()
