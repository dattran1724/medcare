"""Read-only conversation oversight for administrators."""
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import AwareDatetime, Field

from medcare_backend.auth import require_role
from medcare_backend.doctor_api import DoctorNotifications
from medical_chatbot.schemas.base import Schema
from medical_chatbot.schemas.clinical_state import (
    CaseRisk, ClinicalData, MedicalHistory, PatientInfo, PresentIllness, Workflow, WorkflowStatus,
)
from medical_chatbot.schemas.consultation import EvidenceSource
from medical_chatbot.schemas.conversation import Message
from medical_chatbot.schemas.risk import ProcessingError

VIETNAM = timezone(timedelta(hours=7))


class ConversationRow(Schema):
    conversation_id: str
    patient_id: str
    message_count: int
    updated_at: AwareDatetime | None = None
    status: WorkflowStatus | None = None
    danger: bool


class ConversationPage(Schema):
    items: list[ConversationRow]
    total: int


class CaseOverview(Schema):
    case_id: str
    chief_complaint: str | None
    status: str
    response_mode: str
    current: bool
    active_doctor_id: str | None
    workflow: Workflow
    risk_assessment: CaseRisk
    present_illness: PresentIllness
    clinical_data: ClinicalData


class ConsultationOverview(Schema):
    status: str
    summary: str | None = None
    assessment: str | None = None
    recommendations: list[str] = Field(default_factory=list)
    safety_decision: str | None = None
    sources: list[EvidenceSource] = Field(default_factory=list)
    error: ProcessingError | None = None


class ConversationDetail(Schema):
    conversation_id: str
    patient_id: str
    patient_info: PatientInfo
    medical_history: MedicalHistory
    cases: list[CaseOverview]
    consultation: ConsultationOverview | None = None


class HistoryMessage(Schema):
    message_id: str
    role: str
    content: str
    timestamp: AwareDatetime
    doctor_id: str | None
    case_ids: list[str]
    processing_errors: list[ProcessingError]
    retry_count: int


class HistoryPage(Schema):
    items: list[HistoryMessage]
    total: int


def consultation_overview(record):
    if not record or record.get("purpose", "USER_CONCLUSION") != "USER_CONCLUSION":
        return None
    result = ConsultationOverview(
        status=record["status"], error=record.get("error"),
        safety_decision=(record.get("safety_check") or {}).get("decision"),
    )
    # Only expose clinical conclusions that already passed Agent 3.
    if result.status == "READY_FOR_REVIEW" and result.safety_decision == "PASS":
        result.summary = record.get("summary")
        result.assessment = record.get("preliminary_assessment") or record.get("working_assessment")
        result.recommendations = record.get("recommendations", [])
        result.sources = [EvidenceSource.model_validate(source) for source in record.get("rag_sources", [])]
    return result


def build_admin_router(store, load_session) -> APIRouter:
    router = APIRouter(prefix="/admin/conversations", tags=["Admin conversations"])

    def authorize(request, response):
        require_role(store, request, "ADMIN")
        response.headers["Cache-Control"] = "no-store"

    @router.get("", response_model=ConversationPage)
    def conversations(request: Request, response: Response,
                      patient_id: str | None = Query(None, min_length=1, max_length=200),
                      status: WorkflowStatus | None = None, danger: bool | None = None,
                      date_from: date | None = None, date_to: date | None = None,
                      offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
        with store.transaction():
            authorize(request, response)
            if date_from and date_to and date_from > date_to:
                raise HTTPException(422, "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")
            since = datetime.combine(date_from, time.min, VIETNAM) if date_from else None
            until = datetime.combine(date_to + timedelta(days=1), time.min, VIETNAM) if date_to and date_to < date.max else None
            rows, total = store.list_conversations(offset, limit, patient_id=patient_id, status=status,
                                                  danger=danger, since=since, until=until)
            return ConversationPage(items=rows, total=total)

    @router.get("/{conversation_id}", response_model=ConversationDetail)
    def detail(conversation_id: str, request: Request, response: Response):
        with store.transaction():
            authorize(request, response)
            conversation = load_session(conversation_id).conversation
            state = conversation.clinical_state
            consultation = store.get("patient_consultation_replies", (conversation_id,))
            if consultation is None:
                consultation = store.get("consultation_replies", conversation_id)
            return ConversationDetail(
                conversation_id=conversation_id, patient_id=conversation.patient_id,
                patient_info=state.patient_info, medical_history=state.medical_history,
                cases=[CaseOverview(
                    **case.model_dump(include=set(CaseOverview.model_fields) - {"current"}),
                    current=case.case_id == state.current_case_id,
                ) for case in state.cases],
                consultation=consultation_overview(consultation),
            )

    @router.get("/{conversation_id}/messages", response_model=HistoryPage)
    def messages(conversation_id: str, request: Request, response: Response,
                 offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
        with store.transaction():
            authorize(request, response)
            if hasattr(store, "history_page"):
                records, total = store.history_page(conversation_id, offset, limit)
                if records is None:
                    raise HTTPException(404, "Conversation not found")
                page = [Message.model_validate(record) for record in records]
            else:
                messages = load_session(conversation_id).conversation.messages
                total, page = len(messages), messages[offset:offset + limit]
            diagnostics = store.turn_diagnostics(conversation_id, [msg.message_id for msg in page if msg.role == "USER"])
            items = []
            for message in page:
                errors, retries = diagnostics.get(message.message_id, ([], 0))
                items.append(HistoryMessage(
                    **message.model_dump(include=set(HistoryMessage.model_fields) & set(Message.model_fields)),
                    processing_errors=errors, retry_count=retries,
                ))
            return HistoryPage(items=items, total=total)

    @router.get("/{conversation_id}/handoffs", response_model=DoctorNotifications)
    def handoffs(conversation_id: str, request: Request, response: Response,
                 offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
        with store.transaction():
            authorize(request, response)
            load_session(conversation_id)
            items, total = store.list_doctor_notifications(offset, limit, conversation_id=conversation_id)
            return DoctorNotifications(items=items, total=total)

    return router
