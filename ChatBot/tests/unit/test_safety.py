from medical_chatbot.agents.safety import check_consultation
from medical_chatbot.schemas.consultation import ConsultationOutput
from medical_chatbot.schemas.risk import RiskResult
from tests.unit.test_consultation import context, audit
from medical_chatbot.agents.safety.checker import consultation_claims, consultation_digest
from medical_chatbot.schemas.consultation import ConclusionReview, EvidenceSource
import pytest


def test_safe_grounded_draft_passes():
    data = context()
    output = ConsultationOutput(status="READY_FOR_REVIEW", summary="Grounded summary",
        draft_response="Safe draft", working_assessment="Preliminary assessment",
        risk_rationale="No danger identified", safety_net=["Seek care if worse"],
        evidence_ids=["c1"], rag_sources=[EvidenceSource(chunk_id="c1", source="synthetic.md")])
    output.conclusion_review = ConclusionReview(**audit(claims=consultation_claims(output)))
    output.conclusion_review.draft_hash = consultation_digest(output)
    result = check_consultation(data, output)
    assert result.decision == "PASS"
    assert not result.requires_doctor


@pytest.mark.parametrize("criterion", ["explanation", "actions", "follow_up", "consistency"])
@pytest.mark.parametrize("defect", ["missing", "failed"])
def test_grounded_claims_cannot_bypass_patient_answer_quality(criterion, defect):
    from tests.unit.test_consultation import answer
    output = ConsultationOutput(**answer(), rag_sources=[EvidenceSource(chunk_id="c1", source="synthetic.md")])
    output.conclusion_review = ConclusionReview(**audit(claims=consultation_claims(output)))
    output.conclusion_review.draft_hash = consultation_digest(output)
    check = next(c for c in output.conclusion_review.checks if c.claim_id == f"quality:{criterion}")
    if defect == "missing":
        output.conclusion_review.checks.remove(check)
    else:
        check.supported = False
        check.reason = "Useful structured content is absent from the patient-facing answer."
    original = output.draft_response
    result = check_consultation(context(), output)
    assert result.decision == "FAIL"
    assert output.draft_response == original


def test_doctor_summary_does_not_require_patient_advice_quality_checks():
    from tests.unit.test_consultation import answer
    output = ConsultationOutput(**answer(purpose="DOCTOR_SUMMARY"))
    assert not any(key.startswith("quality:") for key in consultation_claims(output))


@pytest.mark.parametrize("corruption", ["no_review", "unsupported", "unreviewed_action", "source_mismatch", "stale_text", "stale_assessment"])
def test_source_ids_alone_cannot_pass_a_missing_or_stale_clinical_review(corruption):
    output = ConsultationOutput(status="READY_FOR_REVIEW", summary="Summary",
        working_assessment="Assessment", draft_response="Draft", risk_rationale="Risk rationale",
        recommendations=["Care action"], recommendation_evidence={"Care action": ["c1"]},
        safety_net=["Warning"], evidence_ids=["c1"],
        rag_sources=[EvidenceSource(chunk_id="c1", source="synthetic.md")])
    output.conclusion_review = ConclusionReview(**audit(claims=consultation_claims(output)))
    output.conclusion_review.draft_hash = consultation_digest(output)
    if corruption == "no_review":
        output.conclusion_review = None
    elif corruption == "unsupported":
        output.conclusion_review.checks[0].supported = False
    elif corruption == "unreviewed_action":
        output.recommendations.append("Another action")
        output.recommendation_evidence["Another action"] = ["c1"]
    elif corruption == "source_mismatch":
        output.rag_sources.append(EvidenceSource(chunk_id="c2", source="other.md"))
        next(c for c in output.conclusion_review.checks
             if c.claim_id == "recommendations:0").evidence_ids = ["c2"]
    elif corruption == "stale_text":
        output.draft_response = "Changed advice with the same claim IDs."
    else:
        output.leading_explanation = "Changed structured diagnosis, unchanged final text."
    assert check_consultation(context(), output).decision == "FAIL"


def test_missing_evidence_fails_without_rewriting_draft():
    data = context()
    output = ConsultationOutput(status="READY_FOR_REVIEW", summary="Summary",
        draft_response="Draft", working_assessment="Assessment",
        risk_rationale="No danger identified", safety_net=["Seek care if worse"],
        evidence_ids=["unknown"])
    result = check_consultation(data, output)
    assert result.decision == "FAIL"
    assert result.requires_doctor


def test_dangerous_result_fails_safety_check():
    data = context()
    data.risk = RiskResult(assessment_status="ASSESSED", result="DANGEROUS",
                           reason="Danger found", signals=[{"description": "signal",
                           "source": {"message_id": "m1", "source_text": "signal"}}])
    output = ConsultationOutput(status="READY_FOR_REVIEW", summary="Summary",
                                draft_response="Draft", working_assessment="Assessment",
                                risk_rationale="Danger found", safety_net=["Seek care now"],
                                evidence_ids=["c1"])
    assert check_consultation(data, output).decision == "FAIL"


def test_generic_user_conclusion_fails_safety_check():
    data = context()
    output = ConsultationOutput(
        status="READY_FOR_REVIEW", purpose="USER_CONCLUSION", summary="Recorded",
        draft_response="Please monitor.",
        working_assessment="Cause is unconfirmed from the supplied information.",
        risk_rationale="No danger established", safety_net=["Seek care if worse"],
        evidence_ids=["c1"],
    )
    result = check_consultation(data, output)
    assert result.decision == "FAIL"
    assert any("claim-level clinical review" in item for item in result.failed_checks)
