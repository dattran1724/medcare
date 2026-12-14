from typing import Literal

from pydantic import Field, model_validator

from .base import NonEmpty, Schema
from .clinical_state import ClinicalState
from .conversation import Conversation
from .facts import Fact, FactField
from .requirements import Requirement
from .risk import RiskResult, ProcessingError
from medical_chatbot.clinical.state_merger import PendingConflict
from .safety import SafetyCheckResult


class ConsultationInput(Schema):
    conversation: Conversation
    clinical_state: ClinicalState
    facts: list[Fact] = Field(default_factory=list)
    conflicts: list[PendingConflict] = Field(default_factory=list)
    risk: RiskResult = Field(default_factory=RiskResult)
    rag_evidence_ids: list[NonEmpty] = Field(default_factory=list)
    purpose: Literal["USER_CONCLUSION", "DOCTOR_SUMMARY"] = "USER_CONCLUSION"


class EvidenceSource(Schema):
    chunk_id: NonEmpty
    source: NonEmpty
    pages: list[int] = Field(default_factory=list)
    heading_path: list[str] = Field(default_factory=list)


class EvidenceRequirement(Schema):
    key: NonEmpty
    target: FactField
    priority: Literal["CRITICAL", "HIGH", "OPTIONAL"]
    reason: NonEmpty
    evidence_ids: list[NonEmpty] = Field(min_length=1)


class SourceSupport(Schema):
    chunk_id: NonEmpty
    statement: NonEmpty = Field(max_length=700)


class EvidenceReview(Schema):
    """LLM's structured classification of retrieved medical evidence."""

    action: Literal["NEED_MORE_INFO", "READY_FOR_REVIEW", "HANDOFF_DOCTOR"]
    search_web_required: bool = False
    web_query: NonEmpty | None = Field(default=None, max_length=240)
    evidence_type: Literal[
        "INTAKE_GUIDANCE", "CLINICAL_GUIDELINE", "RISK_GUIDANCE",
        "TREATMENT_GUIDANCE", "INSUFFICIENT",
    ]
    supported_claims: list[NonEmpty] = Field(max_length=5)
    assessment_support: list[SourceSupport] = Field(max_length=3)
    management_support: list[SourceSupport] = Field(max_length=3)
    decision_criteria: list[EvidenceRequirement] = Field(max_length=8)
    requirements: list[EvidenceRequirement] = Field(max_length=5)
    missing_fields: list[FactField] = Field(max_length=5)
    evidence_ids: list[NonEmpty]
    reason: NonEmpty = Field(max_length=1000)

    @model_validator(mode="after")
    def check_selected_sources(self):
        if not self.evidence_ids and (self.action != "HANDOFF_DOCTOR" or self.evidence_type != "INSUFFICIENT"):
            raise ValueError("Only an insufficient evidence review may select no sources")
        return self


class ExplanationDetail(Schema):
    """Evidence-backed reasoning for one possible clinical explanation."""

    name: NonEmpty
    why_it_fits: NonEmpty
    what_is_missing_or_against: NonEmpty
    evidence_ids: list[NonEmpty] = Field(min_length=1)


class GroundingCheck(Schema):
    claim_id: NonEmpty
    supported: bool
    evidence_ids: list[NonEmpty]
    reason: NonEmpty = Field(max_length=300)


class ConflictImpact(Schema):
    conflict_id: NonEmpty
    blocks_conclusion: bool
    reason: NonEmpty = Field(max_length=700)
    evidence_ids: list[NonEmpty] = Field(min_length=1)


class ConclusionReview(Schema):
    """Semantic check of the draft against patient data and retrieved evidence."""

    decision: Literal["PASS", "REVISE", "NEED_MORE_INFO"]
    reason: NonEmpty = Field(max_length=600)
    issues: list[NonEmpty] = Field(default_factory=list, max_length=5)
    requirements: list[EvidenceRequirement] = Field(default_factory=list, max_length=3)
    checks: list[GroundingCheck] = Field(max_length=40)
    draft_hash: NonEmpty | None = Field(default=None, description="Server assigned; omit or return null.")
    search_web_required: bool = False
    web_query: NonEmpty | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def check_decision(self):
        if self.decision == "NEED_MORE_INFO" and not self.requirements:
            raise ValueError("NEED_MORE_INFO requires supported questions")
        if self.decision == "PASS" and (self.issues or self.requirements or self.search_web_required):
            raise ValueError("PASS cannot contain unresolved issues or questions")
        if self.search_web_required and (self.decision != "REVISE" or not self.web_query):
            raise ValueError("An evidence gap requires REVISE and a targeted web query")
        return self


class ConsultationAnswer(Schema):
    status: Literal["NEED_MORE_INFO", "READY_FOR_REVIEW", "HANDOFF_DOCTOR"]
    purpose: Literal["USER_CONCLUSION", "DOCTOR_SUMMARY"] = "USER_CONCLUSION"
    summary: NonEmpty
    problem_statement: NonEmpty | None = None
    working_assessment: NonEmpty | None = None
    leading_explanation: NonEmpty | None = None
    leading_explanation_reason: NonEmpty | None = None
    possible_explanations: list[NonEmpty] = Field(default_factory=list)
    explanation_details: list[ExplanationDetail] = Field(default_factory=list)
    risk_level: NonEmpty | None = None
    risk_rationale: NonEmpty | None = None
    diagnosis_status: NonEmpty | None = None
    urgency: NonEmpty | None = None
    findings: list[NonEmpty] = Field(default_factory=list)
    confirmed_findings: list[NonEmpty] = Field(default_factory=list)
    preliminary_assessment: NonEmpty | None = None
    uncertainties: list[NonEmpty] = Field(default_factory=list)
    recommendations: list[NonEmpty] = Field(default_factory=list)
    danger_signs: list[NonEmpty] = Field(default_factory=list)
    safety_net: list[NonEmpty] = Field(default_factory=list)
    follow_up_plan: NonEmpty | None = None
    doctor_handoff: bool = False
    requirements: list[Requirement] = Field(default_factory=list)
    draft_response: NonEmpty | None = None
    evidence_ids: list[NonEmpty] = Field(default_factory=list)
    recommendation_evidence: dict[str, list[NonEmpty]] = Field(default_factory=dict)
    doctor_reason: NonEmpty | None = None
    conflict_impacts: list[ConflictImpact] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_status(self):
        if self.status == "NEED_MORE_INFO" and not self.requirements:
            raise ValueError("NEED_MORE_INFO requires requirements")
        if self.status == "HANDOFF_DOCTOR" and not self.doctor_reason:
            raise ValueError("HANDOFF_DOCTOR requires doctor_reason")
        if self.status == "READY_FOR_REVIEW" and not self.draft_response:
            raise ValueError("READY_FOR_REVIEW requires draft_response")
        return self


class ConsultationOutput(Schema):
    status: Literal["NEED_MORE_INFO", "READY_FOR_REVIEW", "HANDOFF_DOCTOR", "FAILED"]
    purpose: Literal["USER_CONCLUSION", "DOCTOR_SUMMARY"] = "USER_CONCLUSION"
    summary: NonEmpty | None = None
    problem_statement: NonEmpty | None = None
    working_assessment: NonEmpty | None = None
    leading_explanation: NonEmpty | None = None
    leading_explanation_reason: NonEmpty | None = None
    possible_explanations: list[NonEmpty] = Field(default_factory=list)
    explanation_details: list[ExplanationDetail] = Field(default_factory=list)
    risk_level: NonEmpty | None = None
    risk_rationale: NonEmpty | None = None
    diagnosis_status: NonEmpty | None = None
    urgency: NonEmpty | None = None
    findings: list[NonEmpty] = Field(default_factory=list)
    confirmed_findings: list[NonEmpty] = Field(default_factory=list)
    preliminary_assessment: NonEmpty | None = None
    uncertainties: list[NonEmpty] = Field(default_factory=list)
    recommendations: list[NonEmpty] = Field(default_factory=list)
    danger_signs: list[NonEmpty] = Field(default_factory=list)
    safety_net: list[NonEmpty] = Field(default_factory=list)
    follow_up_plan: NonEmpty | None = None
    doctor_handoff: bool = False
    requirements: list[Requirement] = Field(default_factory=list)
    draft_response: NonEmpty | None = None
    evidence_ids: list[NonEmpty] = Field(default_factory=list)
    recommendation_evidence: dict[str, list[NonEmpty]] = Field(default_factory=dict)
    rag_sources: list[EvidenceSource] = Field(default_factory=list)
    doctor_reason: NonEmpty | None = None
    error: ProcessingError | None = None
    safety_check: SafetyCheckResult | None = None
    evidence_review: EvidenceReview | None = None
    conclusion_review: ConclusionReview | None = None
    search_web_required: bool = False
    conflict_impacts: list[ConflictImpact] = Field(default_factory=list)
    conflict_input_hash: NonEmpty | None = None
