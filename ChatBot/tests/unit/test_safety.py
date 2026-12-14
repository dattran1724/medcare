from medical_chatbot.agents.safety import check_consultation
from medical_chatbot.schemas.consultation import ConsultationOutput
from medical_chatbot.schemas.risk import RiskResult
from tests.unit.test_consultation import context, audit
from medical_chatbot.agents.safety.checker import consultation_claims, consultation_digest
from medical_chatbot.schemas.consultation import ConclusionReview, EvidenceSource
import pytest


@pytest.mark.parametrize("defect", ["none", "missing_impact", "missing_check", "unsupported_impact",
                                  "source_mismatch", "blocking", "stale_input", "unanswered"])
def test_conflict_conclusion_requires_current_complete_source_backed_review(defect):
    from tests.unit.test_consultation import conflicted_context, conflict_answer, model_for, rag
    from medical_chatbot.agents.consultation.evaluator import evaluate_consultation
    data = conflicted_context()
    output = evaluate_consultation(data, rag=rag(), generate_json=model_for(conflict_answer()))
    assert output.status == "READY_FOR_REVIEW"
    if defect == "missing_impact":
        output.conflict_impacts = []
        output.conclusion_review.draft_hash = consultation_digest(output)
    elif defect == "missing_check":
        output.conclusion_review.checks = [check for check in output.conclusion_review.checks
                                           if not check.claim_id.startswith("conflict:")]
    elif defect in {"unsupported_impact", "source_mismatch"}:
        check = next(check for check in output.conclusion_review.checks if check.claim_id == "conflict:pending")
        if defect == "unsupported_impact":
            check.supported = False
        else:
            # Both are known medical sources; changing the cited basis is still invalid.
            output.rag_sources.append(EvidenceSource(chunk_id="c2", source="second.md"))
            check.evidence_ids = ["c2"]
    elif defect == "blocking":
        output.conflict_impacts[0].blocks_conclusion = True
        output.conclusion_review.draft_hash = consultation_digest(output)
    elif defect == "stale_input":
        data.clinical_state.cases[0].present_illness.severity = "đau tăng lên"
    elif defect == "unanswered":
        data.conflicts[0].clarification_status = "MISSING"
        data.conflicts[0].answer_source = None
    result = check_consultation(data, output)
    assert result.decision == ("PASS" if defect == "none" else "FAIL")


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


@pytest.mark.parametrize("criterion", ["explanation", "actions", "follow_up", "consistency", "patient_findings"])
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


@pytest.mark.parametrize("ids,expected", [
    (["c1", "m1"], "PASS"), (["c1"], "PASS"), (["m1"], "FAIL"),
    (["c1", "invented"], "FAIL"), (["c1", "old_ai"], "FAIL"),
])
def test_combined_answer_accepts_patient_and_medical_sources_but_requires_medical_support(ids, expected):
    from tests.unit.test_consultation import answer
    from medical_chatbot.schemas.conversation import Message
    data = context()
    data.conversation.messages.append(Message(message_id="old_ai", role="AI", content="Old AI advice",
                                               timestamp="2026-12-11T00:00:00Z"))
    output = ConsultationOutput(**answer(), rag_sources=[EvidenceSource(chunk_id="c1", source="synthetic.md")])
    output.conclusion_review = ConclusionReview(**audit(claims=consultation_claims(output)))
    output.conclusion_review.draft_hash = consultation_digest(output)
    next(c for c in output.conclusion_review.checks if c.claim_id == "draft_response").evidence_ids = ids
    assert check_consultation(data, output).decision == expected


def test_patient_sources_cannot_replace_medical_support_for_a_treatment():
    from tests.unit.test_consultation import answer
    draft = answer()
    draft["recommendation_evidence"] = {draft["recommendations"][0]: ["m1"]}
    output = ConsultationOutput(**draft, rag_sources=[EvidenceSource(chunk_id="c1", source="synthetic.md")])
    output.conclusion_review = ConclusionReview(**audit(claims=consultation_claims(output)))
    output.conclusion_review.draft_hash = consultation_digest(output)
    next(c for c in output.conclusion_review.checks if c.claim_id == "recommendations:0").evidence_ids = ["m1"]
    assert check_consultation(context(), output).decision == "FAIL"


@pytest.mark.parametrize("evidence,expected", [
    ([], "FAIL"), (["c1"], "FAIL"), (["unknown_message"], "FAIL"),
    (["old_ai"], "FAIL"), (["m1"], "PASS"), (["doctor1"], "PASS"),
])
def test_patient_findings_require_patient_evidence_not_medical_documents(evidence, expected):
    from medical_chatbot.schemas.conversation import Message
    from tests.unit.test_consultation import answer
    data = context()
    data.conversation.messages.extend([
        Message(message_id="old_ai", role="AI", content="Prior AI text", timestamp="2026-12-11T00:00:00Z"),
        Message(message_id="doctor1", role="DOCTOR", content="Doctor report", timestamp="2026-12-11T00:01:00Z"),
    ])
    output = ConsultationOutput(**answer(), rag_sources=[EvidenceSource(chunk_id="c1", source="synthetic.md")])
    output.conclusion_review = ConclusionReview(**audit(claims=consultation_claims(output)))
    output.conclusion_review.draft_hash = consultation_digest(output)
    next(c for c in output.conclusion_review.checks if c.claim_id == "quality:patient_findings").evidence_ids = evidence
    assert check_consultation(data, output).decision == expected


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
