"""Synthetic providers verify routing and rejection, not clinical accuracy."""
import json

import pytest

from medical_chatbot.agents.consultation.evaluator import evaluate_consultation
from medical_chatbot.agents.consultation.graph import run_consultation
from medical_chatbot.rag import Citation, IntakeRag, RagResult, RetrievedChunk
from medical_chatbot.schemas.clinical_state import ClinicalCase, ClinicalState
from medical_chatbot.schemas.consultation import ConsultationInput
from medical_chatbot.schemas.conversation import Conversation, Message
from medical_chatbot.schemas.facts import Fact, FactField
from medical_chatbot.schemas.requirements import Requirement
from medical_chatbot.schemas.risk import RiskResult


def context():
    case = ClinicalCase(case_id="case1", chief_complaint="đau đầu", present_illness={
        "onset": "hôm qua", "duration": "một ngày", "course": "không thay đổi",
        "location": "trán", "character": "âm ỉ", "severity": "nhẹ",
    })
    state = ClinicalState(current_case_id=case.case_id, cases=[case])
    return ConsultationInput(
        conversation=Conversation(conversation_id="conv1", patient_id="test",
            clinical_state=state, messages=[Message(message_id="m1", role="USER",
                content="Đau đầu âm ỉ nhẹ từ hôm qua, không thay đổi.", timestamp="2026-12-09T00:00:00Z")]),
        clinical_state=state,
        risk=RiskResult(assessment_source="LLM_SCREENING", assessment_status="ASSESSED",
                        result="SAFE", reason="No reported danger signal"),
        rag_evidence_ids=["c1"],
    )


def rag():
    return RagResult(status="READY", retrieval_source="ATLAS",
        evidence=[Citation(chunk_id="c1")], sources=[RetrievedChunk(
            chunk_id="c1", text=("Synthetic guidance: assess sudden onset and neurological symptoms before classifying headache. "
                                 "Synthetic interpretation. Synthetic care action."),
            source="synthetic-guide.md")])


def requirement(key="onset_pattern", target="clinical_data.other"):
    return dict(key=key, target=target, priority="HIGH",
        reason="Cơn đau xuất hiện đột ngột hay tăng dần? Cần biết để đánh giá mức độ khẩn cấp.",
        evidence_ids=["c1"])


def evidence_review(action="READY_FOR_REVIEW", **changes):
    return dict(action=action, evidence_type="CLINICAL_GUIDELINE",
        supported_claims=["Synthetic evidence supports a bounded interpretation after screening."],
        assessment_support=[dict(chunk_id="c1", statement="Synthetic interpretation.")],
        management_support=[dict(chunk_id="c1", statement="Synthetic care action.")],
        decision_criteria=[requirement("severity", "present_illness.severity")],
        requirements=[], missing_fields=[], evidence_ids=["c1"], reason="Tài liệu phù hợp với ca hiện tại.") | changes


def audit(decision="PASS", claims=None, **changes):
    from medical_chatbot.agents.safety.checker import consultation_claims
    from medical_chatbot.schemas.consultation import ConsultationAnswer
    claims = claims if claims is not None else consultation_claims(ConsultationAnswer(**answer()))
    return dict(decision=decision, reason="Đã đối chiếu dữ liệu và căn cứ.",
                issues=[], requirements=[], checks=[dict(claim_id=key, supported=True,
                    evidence_ids=["m1"] if key == "quality:patient_findings" else ["c1"],
                    reason="Synthetic source supports this claim.") for key in claims]) | changes


def answer(**changes):
    return dict(
        status="READY_FOR_REVIEW", summary="Đau đầu nhẹ một ngày, không thay đổi.",
        problem_statement="Đau đầu trán âm ỉ nhẹ một ngày.",
        working_assessment="Nhận định sơ bộ được tạo bởi mô hình cho dữ liệu kiểm thử.",
        leading_explanation="Nhận định do model cung cấp",
        leading_explanation_reason="Các đặc điểm đã khai báo phù hợp với căn cứ tổng hợp.",
        explanation_details=[dict(name="Nhận định do model cung cấp", why_it_fits="Đặc điểm trong dữ liệu kiểm thử.",
            what_is_missing_or_against="Chưa khám trực tiếp.", evidence_ids=["c1"])],
        possible_explanations=[], risk_level="NOT_ESTABLISHED", risk_rationale="Chưa hoàn tất đánh giá trực tiếp.",
        diagnosis_status="UNCONFIRMED", urgency="MONITOR_AND_FOLLOW_UP",
        confirmed_findings=["Đau đầu một ngày."], uncertainties=["Chưa khám trực tiếp."],
        recommendations=["Hành động được tài liệu kiểm thử hỗ trợ."],
        recommendation_evidence={"Hành động được tài liệu kiểm thử hỗ trợ.": ["c1"]},
        danger_signs=["Dấu hiệu cảnh báo được tài liệu kiểm thử hỗ trợ."],
        safety_net=["Đi khám ngay nếu xuất hiện dấu hiệu cảnh báo."],
        follow_up_plan="Theo dõi thay đổi, đi khám nếu triệu chứng kéo dài.",
        draft_response="Đây là câu trả lời do mô hình viết, có nhận định, căn cứ, hướng xử lý và theo dõi.",
        evidence_ids=["c1"], requirements=[],
    ) | changes


def model_for(draft=None, review=None, critique=None):
    def generate(payload, **_kwargs):
        task = payload["task"]
        if task == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE":
            return json.dumps(review or evidence_review())
        if task == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            return json.dumps(critique or audit(claims=payload["claims"]))
        if task == "PLAN_MISSING_MEDICAL_EVIDENCE_SEARCH":
            return json.dumps({"search_query": (review or {}).get("web_query") or "adult headache management guideline"})
        return json.dumps(draft or answer())
    return generate


def test_assessment_review_supports_mixed_evidence_but_needs_a_medical_source():
    def model(patient_ids_only):
        def provider(payload, **kwargs):
            if payload["task"] != "REVIEW_MEDICAL_CONSULTATION_DRAFT":
                return model_for()(payload, **kwargs)
            assert payload["claim_evidence_rules"]["assessment"] == "mixed"
            assert payload["medical_evidence_ids"] == ["c1"]
            review = audit(claims=payload["claims"])
            checks = {check["claim_id"]: check for check in review["checks"]}
            checks["assessment"]["evidence_ids"] = ["m1"] if patient_ids_only else ["m1", "c1"]
            checks["diagnosis_status"]["evidence_ids"] = []
            return json.dumps(review)
        return provider

    ready = evaluate_consultation(context(), rag=rag(), generate_json=model(False))
    assert ready.status == "READY_FOR_REVIEW"
    assert answer()["problem_statement"] in ready.draft_response
    blocked = evaluate_consultation(context(), rag=rag(), generate_json=model(True))
    assert blocked.status == "FAILED" and blocked.draft_response is None
    assert "Claim assessment requires medical evidence" in blocked.error.message


def test_self_reported_history_and_test_cannot_be_promoted_even_by_a_passing_review():
    from medical_chatbot.agents.safety.checker import check_consultation, consultation_digest

    data = context()
    case_id = data.clinical_state.current_case_id
    history, test = "Tôi không có bệnh nền đã biết", "test nhanh COVID-19 dương tính"
    data.conversation.messages[0].content += f" {history}; {test}."
    data.facts = [
        Fact(fact_id="history", field="medical_history.conditions", key="bệnh nền đã biết",
             status="ABSENT", source={"message_id": "m1", "source_text": history}),
        Fact(fact_id="test", field="clinical_data.lab_results", key="test nhanh COVID-19",
             status="PRESENT", value="dương tính", target_case_id=case_id,
             source={"message_id": "m1", "source_text": test}),
    ]
    unqualified = {"risk_rationale": "Bạn không có bệnh nền.",
                   "diagnosis_status": "Đã xác định nhiễm COVID-19 qua test nhanh. Chưa cần thêm xét nghiệm phức tạp."}
    faithful = {"risk_rationale": "Bạn cho biết không có bệnh nền đã biết.",
                "diagnosis_status": "Bạn cho biết test nhanh dương tính. Đây là nhận định sơ bộ."}
    repairs = []

    def provider(payload, **kwargs):
        if payload["task"] == "REPAIR_MEDICAL_CONSULTATION_DRAFT":
            repairs.append(payload["quality_error"])
            return json.dumps(answer(**faithful))
        return model_for(draft=answer(**unqualified))(payload, **kwargs)

    ready = evaluate_consultation(data, rag=rag(), generate_json=provider)
    assert len(repairs) == 1 and len(repairs[0]) == 3
    assert check_consultation(data, ready).decision == "PASS"
    bypass = ready.model_copy(deep=True, update=unqualified)
    bypass.conclusion_review.draft_hash = consultation_digest(bypass)
    assert check_consultation(data, bypass).decision == "FAIL"


def test_named_lab_and_opening_request_reach_search_when_atlas_has_no_relevant_source():
    data = context()
    case = data.clinical_state.cases[0]
    case.chief_complaint = "ho khan và rát họng"
    case.clinical_data.lab_results = ["dương tính"]
    opening = "Test nhanh COVID-19 dương tính. Tôi muốn hỏi cách chăm sóc."
    data.conversation.messages[0].content = opening
    data.conversation.messages[0].case_ids = [case.case_id]
    data.facts = [Fact(fact_id="lab1", field="clinical_data.lab_results", key="test nhanh COVID-19",
        status="PRESENT", value="dương tính", source={"message_id": "m1", "source_text": opening},
        target_case_id=case.case_id)]
    calls = []
    chunk = rag().sources[0].model_dump(mode="json")

    def atlas(query):
        calls.append("ATLAS")
        assert "test nhanh COVID-19: dương tính" in query
        return [chunk]

    def web(query):
        calls.append("WEB")
        assert query == "COVID-19 adult outpatient care guideline"
        return [chunk]

    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE":
            assert payload["lab_findings"] == ["test nhanh COVID-19: dương tính"]
            if payload["retrieval_source"] == "ATLAS":
                return json.dumps(evidence_review("HANDOFF_DOCTOR", evidence_type="INSUFFICIENT",
                    evidence_ids=[], supported_claims=[], decision_criteria=[],
                    assessment_support=[], management_support=[]))
        if payload["task"] == "PLAN_MISSING_MEDICAL_EVIDENCE_SEARCH":
            assert payload["lab_findings"] == ["test nhanh COVID-19: dương tính"]
            assert payload["opening_message"] == opening
            return json.dumps({"search_query": "COVID-19 adult outpatient care guideline"})
        return model_for()(payload, **kwargs)

    service = IntakeRag(search_fn=atlas, web_search_fn=web, allow_web_search=True)
    result = run_consultation(data, rag_service=service, generate_json=provider)
    assert calls == ["ATLAS", "WEB"]
    assert result.status == "READY_FOR_REVIEW"


def conflicted_context(status="UNKNOWN"):
    from medical_chatbot.clinical.state_merger import PendingConflict
    data = context()
    fact = Fact(fact_id="old_location", field="present_illness.location", key="location", value="trán",
        status="PRESENT", target_case_id="case1", source=dict(message_id="m1", source_text="Đau đầu"))
    data.facts = [fact]
    data.conflicts = [PendingConflict(old_value="trán", reason="Unconfirmed location", clarification_status=status,
        proposed=fact.model_copy(update={"fact_id": "pending", "value": "gáy"}),
        answer_source=None if status == "MISSING" else dict(message_id="m1", source_text="Đau đầu"))]
    return data


def conflict_answer(blocks=False, conflict_id="pending"):
    limit = "Chưa xác nhận được vị trí đau; không dùng vị trí đang mâu thuẫn làm căn cứ."
    return answer(
        status="HANDOFF_DOCTOR" if blocks else "READY_FOR_REVIEW",
        problem_statement="Đau đầu nhẹ một ngày, chưa rõ vị trí.", uncertainties=[limit],
        doctor_reason="Cần xác minh dữ kiện thiết yếu theo tài liệu kiểm thử." if blocks else None,
        conflict_impacts=[dict(conflict_id=conflict_id, blocks_conclusion=blocks,
            reason=("Theo nguồn kiểm thử, dữ kiện này thiết yếu cho quyết định xử trí." if blocks
                    else "Theo nguồn kiểm thử, các dữ kiện còn lại cho phép nhận định có giới hạn dù chưa rõ vị trí."),
            evidence_ids=["c1"])])


def test_success_preserves_model_content_and_exposes_reviews():
    draft = answer()
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(draft))
    assert result.status == "READY_FOR_REVIEW"
    for text in (draft["leading_explanation"], draft["working_assessment"], draft["leading_explanation_reason"],
                 draft["diagnosis_status"], draft["follow_up_plan"],
                 *draft["uncertainties"], *draft["recommendations"], *draft["danger_signs"], *draft["safety_net"]):
        assert text in result.draft_response
    assert draft["draft_response"] not in result.draft_response
    assert result.recommendations == draft["recommendations"]
    assert result.leading_explanation == draft["leading_explanation"]
    assert result.conclusion_review.decision == "PASS"
    assert result.evidence_review.evidence_ids == ["c1"]


def test_previous_ai_conclusions_are_not_reused_as_clinical_evidence():
    data = context()
    data.conversation.messages.extend([
        Message(message_id="old_ai", role="AI", content="OLD AI DIAGNOSIS AND PLAN",
                timestamp="2026-12-09T00:01:00Z"),
        Message(message_id="doctor", role="DOCTOR", content="Documented doctor observation",
                timestamp="2026-12-09T00:02:00Z"),
    ])
    original = data.model_dump()
    checked = []
    def provider(payload, **kwargs):
        if payload["task"] in {"MEDICAL_CONSULTATION_DRAFT", "REVIEW_MEDICAL_CONSULTATION_DRAFT"}:
            checked.append(payload["task"])
            assert [m["role"] for m in payload["input"]["conversation"]["messages"]] == ["USER", "DOCTOR"]
            assert "OLD AI DIAGNOSIS AND PLAN" not in json.dumps(payload)
            assert payload["input"]["clinical_state"] == data.clinical_state.model_dump(mode="json")
        return model_for()(payload, **kwargs)
    assert evaluate_consultation(data, rag=rag(), generate_json=provider).status == "READY_FOR_REVIEW"
    assert len(checked) == 2
    assert data.model_dump() == original


def test_doctor_summary_uses_saved_findings_without_medical_tools_or_patient_advice():
    data = context().model_copy(update={"purpose": "DOCTOR_SUMMARY"})
    def forbidden(*_args, **_kwargs):
        pytest.fail("A factual doctor summary must not depend on medical retrieval or an LLM")
    class Service:
        assess = forbidden
    result = run_consultation(data, rag_service=Service(), generate_json=forbidden)
    assert result.status == "READY_FOR_REVIEW"
    assert "đau đầu" in result.draft_response and "âm ỉ" in result.draft_response
    assert result.conclusion_review is None and result.evidence_review is None
    assert not result.rag_sources and result.evidence_ids == ["m1"]
    assert not result.recommendations and result.working_assessment is None


@pytest.mark.parametrize("criterion", ["explanation", "actions", "follow_up", "consistency", "patient_findings"])
def test_quality_failure_repairs_prose_without_reasking_known_facts(criterion):
    calls = []
    improved = "Nhận định có lý giải, hành động cụ thể và các mức theo dõi từ nguồn kiểm thử."
    def provider(payload, **kwargs):
        calls.append(payload["task"])
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            review = audit(claims=payload["claims"])
            check = next(c for c in review["checks"] if c["claim_id"] == f"quality:{criterion}")
            if criterion != "patient_findings":
                check["evidence_ids"] = []  # Prose quality is not a medical source claim.
            if payload["draft"]["recommendations"] != [improved]:
                check.update(supported=False, reason="The actual answer omits useful available detail.")
            return json.dumps(review)  # An overall PASS cannot waive a failed criterion.
        if payload["task"] == "REPAIR_MEDICAL_CONSULTATION_DRAFT":
            assert any(f"quality:{criterion}" in issue for issue in payload["quality_error"]["issues"])
            assert answer()["recommendations"][0] in payload["previous_answer"]["draft_response"]
            return json.dumps(answer(recommendations=[improved], recommendation_evidence={improved: ["c1"]}))
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW" and improved in result.draft_response
    assert not result.requirements and not result.search_web_required and not result.doctor_handoff
    assert calls.count("REVIEW_MEDICAL_CONSULTATION_DRAFT") == 2
    assert calls.count("REPAIR_MEDICAL_CONSULTATION_DRAFT") == 1
    assert calls.count("REVIEW_RETRIEVED_MEDICAL_EVIDENCE") == 1


@pytest.mark.parametrize("criterion", ["actions", "patient_findings"])
def test_persistent_answer_quality_failure_is_not_waived_after_repair(criterion):
    calls = []
    def provider(payload, **kwargs):
        calls.append(payload["task"])
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            review = audit(claims=payload["claims"])
            next(c for c in review["checks"] if c["claim_id"] == f"quality:{criterion}").update(
                supported=False, reason="The reviewed content defect persists after repair.")
            return json.dumps(review)
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "FAILED"
    assert not result.doctor_handoff and not result.requirements and not result.search_web_required
    assert calls.count("REVIEW_MEDICAL_CONSULTATION_DRAFT") == 2
    assert calls.count("REPAIR_MEDICAL_CONSULTATION_DRAFT") == 1


def test_diagnostic_certainty_is_reviewed_before_publishing_test_decisions():
    def provider(payload, **kwargs):
        if payload["task"] == "MEDICAL_CONSULTATION_DRAFT":
            return json.dumps(answer(diagnosis_status="Imaging is unnecessary."))
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            review = audit(claims=payload["claims"])
            if payload["draft"]["diagnosis_status"] == "Imaging is unnecessary.":
                next(c for c in review["checks"] if c["claim_id"] == "diagnosis_status").update(
                    supported=False, reason="History alone and this source do not justify that imaging decision.")
            return json.dumps(review)
        if payload["task"] == "REPAIR_MEDICAL_CONSULTATION_DRAFT":
            return json.dumps(answer(diagnosis_status="Preliminary interpretation from reported history."))
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert "Imaging is unnecessary." not in result.draft_response
    assert "Preliminary interpretation from reported history." in result.draft_response


@pytest.mark.parametrize("unsupported,corrected", [
    ("Không có dấu hiệu thần kinh khu trú.", "Bạn cho biết không yếu liệt hay tê; chưa có kết quả khám thần kinh."),
    ("Nhiệt độ bình thường.", "Bạn chưa đo nhiệt độ vì không có nhiệt kế."),
    ("Không dị ứng thuốc.", "Bạn chưa biết tiền sử dị ứng thuốc."),
])
def test_patient_finding_repair_preserves_the_useful_conclusion(unsupported, corrected):
    data = context()
    data.conversation.messages[0].content += (
        " Tôi không yếu liệt hay tê. Tôi chưa đo nhiệt độ vì không có nhiệt kế. "
        "Tôi chưa biết tiền sử dị ứng thuốc.")
    tasks = []
    def provider(payload, **kwargs):
        task = payload["task"]
        tasks.append(task)
        if task == "MEDICAL_CONSULTATION_DRAFT":
            return json.dumps(answer(risk_rationale=unsupported))
        if task == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            review = audit(claims=payload["claims"])
            assert "m1" in payload["patient_evidence_ids"]
            if payload["draft"]["risk_rationale"] == unsupported:
                next(c for c in review["checks"] if c["claim_id"] == "quality:patient_findings").update(
                    supported=False, reason="The exact finding exceeds the user's reported history.")
            return json.dumps(review)  # Other checks and the overall PASS must not waive this defect.
        if task == "REPAIR_MEDICAL_CONSULTATION_DRAFT":
            assert any("quality:patient_findings" in issue for issue in payload["quality_error"]["issues"])
            return json.dumps(answer(risk_rationale=corrected))
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(data, rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW" and corrected in result.draft_response
    assert unsupported not in result.draft_response
    assert result.recommendations == answer()["recommendations"]
    assert result.leading_explanation == answer()["leading_explanation"]
    assert not result.requirements and not result.search_web_required and not result.doctor_handoff
    assert tasks.count("REPAIR_MEDICAL_CONSULTATION_DRAFT") == 1
    from medical_chatbot.agents.safety import check_consultation
    assert check_consultation(data, result).decision == "PASS"


def test_single_repair_receives_all_structural_errors():
    repairs = []
    def provider(payload, **kwargs):
        if payload["task"] == "MEDICAL_CONSULTATION_DRAFT":
            return json.dumps(answer(leading_explanation="Different name",
                                     recommendation_evidence={}, urgency="unspecified"))
        if payload["task"] == "REPAIR_MEDICAL_CONSULTATION_DRAFT":
            repairs.append(payload)
            errors = payload["quality_error"]
            assert len(errors) == 3
            assert any("leading explanation" in error for error in errors)
            assert any("evidence mapping" in error for error in errors)
            assert any("Urgency" in error for error in errors)
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert result.conclusion_review.decision == "PASS"
    assert len(repairs) == 1


def test_invalid_pass_metadata_repairs_review_without_rewriting_clinical_draft():
    calls = []
    drafts = []
    def provider(payload, **kwargs):
        calls.append(payload["task"])
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            drafts.append(payload["draft"]["draft_response"])
            review = audit(claims=payload["claims"])
            if calls.count(payload["task"]) == 1:
                next(c for c in review["checks"] if c["claim_id"] == "risk")["evidence_ids"] = []
            else:
                assert payload["review_errors"] == ["Claim risk has no supporting evidence IDs"]
                assert payload["draft"]["draft_response"] == drafts[0]
            return json.dumps(review)
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert calls.count("MEDICAL_CONSULTATION_DRAFT") == 1
    assert calls.count("REVIEW_MEDICAL_CONSULTATION_DRAFT") == 2
    assert "REPAIR_MEDICAL_CONSULTATION_DRAFT" not in calls


def test_malformed_review_gets_one_format_repair_against_unchanged_draft():
    calls = []
    drafts = []
    def provider(payload, **kwargs):
        calls.append(payload["task"])
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            drafts.append(payload["draft"]["draft_response"])
            if calls.count(payload["task"]) == 1:
                return "{invalid JSON"
            assert payload["validation_errors"]
            assert payload["draft"]["draft_response"] == drafts[0]
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert calls.count("REVIEW_MEDICAL_CONSULTATION_DRAFT") == 2
    assert "REPAIR_MEDICAL_CONSULTATION_DRAFT" not in calls


@pytest.mark.parametrize("persistent", [False, True])
def test_missing_draft_response_check_repairs_only_review_metadata(persistent):
    tasks, drafts = [], []
    def provider(payload, **kwargs):
        tasks.append(payload["task"])
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            drafts.append(payload["draft"])
            review = audit(claims=payload["claims"])
            if len(drafts) == 2:
                assert payload["review_errors"] == ["Missing claim checks: draft_response"]
                assert drafts[0] == drafts[1]
            if persistent or len(drafts) == 1:
                review["checks"] = [c for c in review["checks"] if c["claim_id"] != "draft_response"]
            return json.dumps(review)
        return model_for()(payload, **kwargs)
    data = context()
    original = data.model_dump()
    result = evaluate_consultation(data, rag=rag(), generate_json=provider)
    assert tasks.count("MEDICAL_CONSULTATION_DRAFT") == 1
    assert tasks.count("REVIEW_MEDICAL_CONSULTATION_DRAFT") == 2
    assert "REPAIR_MEDICAL_CONSULTATION_DRAFT" not in tasks
    assert data.model_dump() == original
    if persistent:
        assert result.status == "FAILED" and result.error.stage == "conclusion_review"
        assert "Missing claim checks: draft_response" in result.error.message
        assert result.error.retryable and not result.doctor_handoff and result.draft_response is None
    else:
        assert result.status == "READY_FOR_REVIEW" and result.conclusion_review.decision == "PASS"


@pytest.mark.parametrize("claim_id,known,expected", [("risk", True, "READY_FOR_REVIEW"),
    ("recommendations:0", True, "FAILED"), ("risk", False, "FAILED"),
    ("quality:consistency", True, "READY_FOR_REVIEW"), ("quality:consistency", False, "FAILED")])
def test_patient_fact_ids_support_reported_risk_history_but_not_treatment(claim_id, known, expected):
    data = context()
    data.facts = [Fact(fact_id=f"patient_fact_{index}", field="present_illness.associated_symptoms",
        key=f"denied_symptom_{index}", value=None, status="ABSENT", target_case_id="case1",
        source={"message_id": "m1", "source_text": "Synthetic symptom denial"}) for index in range(6)]
    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            review = audit(claims=payload["claims"])
            next(c for c in review["checks"] if c["claim_id"] == claim_id)["evidence_ids"] = (
                [f.fact_id for f in data.facts] if known else ["unknown_patient_fact"])
            return json.dumps(review)
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(data, rag=rag(), generate_json=provider)
    assert result.status == expected
    if expected == "READY_FOR_REVIEW":
        from medical_chatbot.agents.safety.checker import check_consultation
        assert check_consultation(data, result).decision == "PASS"


def test_source_review_is_independent_of_patient_answers_and_retains_documents_on_retry():
    retrieved = rag()
    retrieved.sources[0].text = "a" * 5000 + retrieved.sources[0].text + " important guidance at the end"
    attempts = []
    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE":
            attempts.append(payload)
            assert payload["clinical_question"] == "đau đầu"
            assert "case" not in payload and "facts" not in payload and "messages" not in payload
            assert "available_keys" not in payload
            assert "onset_pattern" in payload["field_guidance"]["clinical_data.other"]
            assert "hôm qua" not in json.dumps(payload, ensure_ascii=False)
            assert payload["documents"][0]["text"].endswith("important guidance at the end")
            if len(attempts) == 1:
                return "{bad JSON"
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=retrieved, generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert len(attempts) == 2


def test_source_plan_reuses_existing_question_keys_without_receiving_patient_answers():
    data = context()
    data.facts = [Fact(fact_id="denial", field="present_illness.associated_symptoms",
        key="nausea_vomiting", status="ABSENT", target_case_id="case1",
        source={"message_id": "m1", "source_text": "No nausea or vomiting"})]
    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE":
            assert payload["field_keys"]["present_illness.associated_symptoms"] == ["nausea_vomiting"]
            assert '"status": "ABSENT"' not in json.dumps(payload)
            assert "No nausea or vomiting" not in json.dumps(payload)
            return json.dumps(evidence_review(decision_criteria=[
                requirement("nausea_vomiting", "present_illness.associated_symptoms")]))
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(data, rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW" and not result.requirements


def test_synthesis_only_receives_reviewed_sources():
    retrieved = rag()
    retrieved.sources.append(RetrievedChunk(chunk_id="c2", text="Unrelated condition", source="other.md"))
    def provider(payload, **kwargs):
        if payload["task"] == "MEDICAL_CONSULTATION_DRAFT":
            assert [c["chunk_id"] for c in payload["rag"]["sources"]] == ["c1"]
        return model_for()(payload, **kwargs)
    assert evaluate_consultation(context(), rag=retrieved, generate_json=provider).status == "READY_FOR_REVIEW"


def test_review_failure_does_not_infer_readiness_or_handoff():
    calls = []
    def provider(payload, **_kwargs):
        calls.append(payload["task"])
        return "{invalid"
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "FAILED" and result.error.retryable
    assert not result.doctor_handoff and not result.search_web_required
    assert calls == ["REVIEW_RETRIEVED_MEDICAL_EVIDENCE"] * 2


def test_provider_schema_is_compact_but_local_limits_still_apply():
    from medical_chatbot.schemas.consultation import EvidenceReview, ConsultationAnswer
    from medical_chatbot.agents.intake.question_generator import _compact_schema
    from pydantic import ValidationError
    def provider(payload, **kwargs):
        schema = json.dumps(kwargs["response_schema"])
        assert '"maxItems"' not in schema and '"minItems"' not in schema
        assert '"required"' in schema and '"enum"' in schema
        return model_for()(payload, **kwargs)
    assert evaluate_consultation(context(), rag=rag(), generate_json=provider).status == "READY_FOR_REVIEW"
    wire = _compact_schema(ConsultationAnswer.model_json_schema())
    mapping = wire["properties"]["recommendation_evidence"]["additionalProperties"]
    assert mapping["type"] == "array" and mapping["items"]["type"] == "string"
    assert wire["additionalProperties"] is False
    with pytest.raises(ValidationError):
        EvidenceReview.model_validate(evidence_review(decision_criteria=[requirement()] * 9))


def test_evidence_repair_reports_limits_without_disclosing_patient_values():
    attempts = []
    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE":
            attempts.append(payload.copy())
            if len(attempts) == 1:
                return json.dumps(evidence_review(requirements=[requirement()] * 6))
            errors = payload["validation_errors"]
            assert errors[0]["loc"] == ("requirements",)
            assert errors[0]["type"] == "too_long"
            assert "input" not in errors[0] and "ctx" not in errors[0]
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert len(attempts) == 2


def test_nonretryable_provider_request_is_not_repeated_or_sent_to_doctor():
    from medical_chatbot.agents.intake.question_generator import QuestionGenerationError
    calls = []
    def provider(payload, **_kwargs):
        calls.append(payload["task"])
        raise QuestionGenerationError("Gemini request failed (HTTP 400)", retryable=False)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert len(calls) == 1
    assert result.status == "FAILED" and not result.error.retryable
    assert not result.doctor_handoff


def test_diagnostic_text_without_management_support_requests_targeted_web():
    review = evidence_review(management_support=[], web_query="adult headache self care guideline")
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review))
    assert result.status == "HANDOFF_DOCTOR" and result.search_web_required
    assert result.evidence_review.web_query == "adult headache self care guideline"
    assert result.leading_explanation is None


def test_web_query_uses_the_actual_management_gap_and_patient_features():
    plans = []
    review = evidence_review(management_support=[], web_query="headache red flags checklist")
    def provider(payload, **kwargs):
        if payload["task"] == "PLAN_MISSING_MEDICAL_EVIDENCE_SEARCH":
            plans.append(payload)
            assert payload["missing_evidence"] == ["management"]
            assert payload["patient_features"]["character"] == "âm ỉ"
            return json.dumps({"search_query":"adult tension type headache self care management guideline"})
        return model_for(review=review)(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.search_web_required and len(plans) == 1
    assert "self care" in result.evidence_review.web_query
    assert "red flags" not in result.evidence_review.web_query


def test_support_from_an_unretrieved_document_is_rejected():
    review = evidence_review(web_query="adult headache management guideline",
        management_support=[dict(chunk_id="unknown", statement="Unsupported action")])
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review))
    assert result.status == "FAILED" and not result.search_web_required


def test_specific_question_is_not_satisfied_by_onset_time_or_generic_denial():
    data = context()
    data.facts = [Fact(fact_id="f1", field="present_illness.associated_symptoms",
        key="associated_symptoms", status="ABSENT", value=None, target_case_id="case1",
        source={"message_id": "m1", "source_text": "Không có triệu chứng kèm theo."})]
    review = evidence_review("NEED_MORE_INFO", requirements=[
        requirement(), requirement("neurological_symptoms", "present_illness.associated_symptoms")])
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(review=review))
    assert result.status == "NEED_MORE_INFO"
    assert [r.key for r in result.requirements] == ["onset_pattern", "neurological_symptoms"]


def test_ready_review_cannot_ignore_its_missing_requirements():
    review = evidence_review(requirements=[requirement()])
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review))
    assert result.status == "NEED_MORE_INFO"


def test_ready_label_cannot_waive_document_criteria_missing_from_patient_data():
    data = context()
    data.clinical_state.cases[0].present_illness.character = None
    data.clinical_state.cases[0].present_illness.severity = None
    criteria = [requirement("character", "present_illness.character"),
                requirement("severity", "present_illness.severity"), requirement()]
    tasks = []
    def provider(payload, **kwargs):
        tasks.append(payload["task"])
        return model_for(review=evidence_review(decision_criteria=criteria))(payload, **kwargs)
    result = evaluate_consultation(data, rag=rag(), generate_json=provider)
    assert result.status == "NEED_MORE_INFO"
    assert [r.key for r in result.requirements] == ["character", "severity", "onset_pattern"]
    assert result.draft_response is None
    assert tasks == ["REVIEW_RETRIEVED_MEDICAL_EVIDENCE"]


def test_ready_without_patient_criteria_is_rejected_instead_of_published():
    result = evaluate_consultation(context(), rag=rag(),
        generate_json=model_for(review=evidence_review(decision_criteria=[])))
    assert result.status == "FAILED" and result.draft_response is None


def test_evidence_review_does_not_repeat_satisfied_scalar():
    review = evidence_review("NEED_MORE_INFO", requirements=[requirement("severity", "present_illness.severity")])
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review))
    assert result.status == "READY_FOR_REVIEW"


def test_optional_unknown_criterion_does_not_block_known_required_criteria():
    review = evidence_review("NEED_MORE_INFO", decision_criteria=[
        requirement("severity", "present_illness.severity"), requirement() | {"priority": "OPTIONAL"}])
    assert evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review)).status == "READY_FOR_REVIEW"


def test_conflicting_criterion_targets_are_not_silently_deduplicated():
    review = evidence_review(decision_criteria=[requirement("detail", "clinical_data.other"),
        requirement("detail", "present_illness.character")])
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review))
    assert result.status == "FAILED" and result.draft_response is None


def test_duplicate_criterion_keeps_critical_priority():
    review = evidence_review(decision_criteria=[requirement()],
        requirements=[requirement() | {"priority": "CRITICAL"}])
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review))
    assert len(result.requirements) == 1 and result.requirements[0].priority == "CRITICAL"


@pytest.mark.parametrize("status", ["UNKNOWN", "DECLINED", "UNAVAILABLE"])
def test_unavailable_answer_is_assessed_without_automatic_referral(status):
    data = context()
    data.clinical_state.cases[0].missing_information = [Requirement(
        **requirement(), target_case_id="case1", blocking=True, source="AGENT_2", status=status)]
    review = evidence_review("NEED_MORE_INFO", requirements=[requirement()])
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(review=review))
    assert result.status == "READY_FOR_REVIEW" and not result.requirements
    assert not result.doctor_handoff
    assert data.clinical_state.cases[0].missing_information[0].status == status


def test_unmeasured_vital_stays_unknown_in_bounded_consultation():
    data = context()
    item = requirement("temperature", "clinical_data.vitals")
    data.clinical_state.cases[0].missing_information = [Requirement(
        **item, target_case_id="case1", blocking=True, source="AGENT_2", status="UNAVAILABLE")]
    review = evidence_review("NEED_MORE_INFO", decision_criteria=[item])
    checked = []
    def provider(payload, **kwargs):
        if payload["task"] in {"MEDICAL_CONSULTATION_DRAFT", "REVIEW_MEDICAL_CONSULTATION_DRAFT"}:
            case = payload["input"]["clinical_state"]["cases"][0]
            assert case["clinical_data"]["vitals"] == {}
            assert case["missing_information"][0]["status"] == "UNAVAILABLE"
            checked.append(payload["task"])
        return model_for(review=review, draft=answer(uncertainties=["Temperature has not been measured."]))(payload, **kwargs)
    result = evaluate_consultation(data, rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW" and not result.requirements
    assert "Temperature has not been measured." in result.draft_response
    assert result.risk_level == "NOT_ESTABLISHED" and not data.facts
    assert len(checked) == 2


@pytest.mark.parametrize("stored_key", ["temperature", "nhiet_do"])
def test_consultation_reuses_sourced_temperature_under_bilingual_requirement(stored_key):
    data = context()
    case = data.clinical_state.cases[0]
    data.conversation.messages[0].content += " Nhiệt độ đo 37,8 độ C."
    case.clinical_data.vitals[stored_key] = "37,8 độ C"
    data.facts.append(Fact(fact_id="reading", field="clinical_data.vitals", key=stored_key,
        status="PRESENT", value="37,8 độ C", target_case_id=case.case_id,
        source={"message_id": "m1", "source_text": "Nhiệt độ đo 37,8 độ C"}))
    review = evidence_review("NEED_MORE_INFO", decision_criteria=[
        requirement("nhiệt độ", "clinical_data.vitals"),
        requirement("khó thở", "present_illness.associated_symptoms"),
    ])
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(review=review))
    assert result.status == "NEED_MORE_INFO"
    assert [item.key for item in result.requirements] == ["khó thở"]


def test_essential_unavailable_information_can_still_justify_direct_evaluation():
    data = context()
    item = requirement() | {"priority": "CRITICAL"}
    data.clinical_state.cases[0].missing_information = [Requirement(
        **item, target_case_id="case1", blocking=True, source="AGENT_2", status="UNKNOWN")]
    reason = "The source requires an essential urgent-onset distinction that cannot be established from this history."
    draft = answer(status="HANDOFF_DOCTOR", doctor_reason=reason, draft_response=None)
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(
        draft=draft, review=evidence_review("NEED_MORE_INFO", decision_criteria=[item])))
    assert result.status == "HANDOFF_DOCTOR" and result.doctor_reason == reason
    assert not result.requirements and result.error is None


def test_unavailable_patient_data_does_not_hide_a_medical_evidence_gap():
    data = context()
    data.clinical_state.cases[0].missing_information = [Requirement(
        **requirement(), target_case_id="case1", blocking=True, source="AGENT_2", status="UNKNOWN")]
    review = evidence_review("NEED_MORE_INFO", management_support=[], requirements=[requirement()])
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(review=review))
    assert result.search_web_required and not result.requirements


def test_unspecified_patient_gap_is_a_processing_error_not_a_medical_referral():
    review = evidence_review("NEED_MORE_INFO", decision_criteria=[], requirements=[], missing_fields=[])
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review))
    assert result.status == "FAILED" and result.error is not None
    assert not result.doctor_handoff and not result.requirements


def test_matching_fact_answers_a_specific_question():
    data = context()
    data.clinical_state.cases[0].clinical_data.other = ["tăng dần"]
    data.facts = [Fact(fact_id="f1", field="clinical_data.other", key="onset_pattern",
        value="tăng dần", status="PRESENT", target_case_id="case1",
        source={"message_id": "m1", "source_text": "Tăng dần."})]
    review = evidence_review("NEED_MORE_INFO", requirements=[requirement()])
    assert evaluate_consultation(data, rag=rag(), generate_json=model_for(review=review)).status == "READY_FOR_REVIEW"


@pytest.mark.parametrize("fact_key", ["associated_symptoms", "present_illness.associated_symptoms"])
def test_full_field_requirement_key_matches_existing_general_denial(fact_key):
    data = context()
    data.facts = [Fact(fact_id="f1", field="present_illness.associated_symptoms", key=fact_key,
        status="ABSENT", target_case_id="case1", source={"message_id":"m1", "source_text":"Không có triệu chứng khác."})]
    item = requirement("present_illness.associated_symptoms", "present_illness.associated_symptoms")
    review = evidence_review("NEED_MORE_INFO", decision_criteria=[item])
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(review=review))
    assert result.status == "READY_FOR_REVIEW" and not result.requirements
    assert data.facts[0].key == "associated_symptoms"


@pytest.mark.parametrize("key", ["nausea", "associated_symptoms_nausea", "associated_symptoms.nausea",
                                  "present_illness.associated_symptoms.nausea",
                                  "associated_symptoms_associated_symptoms_nausea"])
def test_redundant_field_prefix_does_not_repeat_a_known_named_symptom(key):
    data = context()
    data.facts = [Fact(fact_id="f1", field="present_illness.associated_symptoms", key=key,
        status="ABSENT", target_case_id="case1", source={"message_id":"m1", "source_text":"Không buồn nôn."})]
    review = evidence_review("NEED_MORE_INFO", decision_criteria=[
        requirement(key, "present_illness.associated_symptoms")])
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(review=review))
    assert result.status == "READY_FOR_REVIEW" and not result.requirements
    assert data.facts[0].key == "nausea"


@pytest.mark.parametrize("review", [
    evidence_review(supported_claims=[], web_query="adult headache management guideline"),
    evidence_review("HANDOFF_DOCTOR"),
    evidence_review(evidence_type="INTAKE_GUIDANCE", web_query="adult headache management guideline"),
])
def test_unusable_review_is_not_overridden_by_a_diagnosis(review):
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(review=review))
    assert result.status == "HANDOFF_DOCTOR"
    assert result.search_web_required == (review["action"] != "HANDOFF_DOCTOR")
    assert result.leading_explanation is None


@pytest.mark.parametrize("changes", [
    {"recommendation_evidence": {}}, {"evidence_ids": ["unknown"]},
    {"danger_signs": []}, {"urgency": "made up urgency"},
    {"explanation_details": []}, {"risk_rationale": None},
])
def test_invalid_draft_is_retryable_failure_not_medical_handoff(changes):
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(draft=answer(**changes)))
    assert result.status == "FAILED" and result.error.retryable
    assert result.draft_response is None and not result.doctor_handoff


def test_semantic_review_requests_real_missing_data_before_conclusion():
    critique = audit("NEED_MORE_INFO", requirements=[requirement()])
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(critique=critique))
    assert result.status == "NEED_MORE_INFO"
    assert result.requirements[0].target == "clinical_data.other"
    assert result.conclusion_review.decision == "NEED_MORE_INFO"
    assert result.draft_response is None


def test_semantic_repair_changes_model_draft_without_code_assigning_diagnosis():
    calls = []
    def provider(payload, **_kwargs):
        task = payload["task"]
        calls.append(task)
        if task == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            if calls.count(task) == 1:
                return json.dumps(audit("REVISE", issues=["Vị trí trán không đủ căn cứ kết luận viêm xoang."]))
            return json.dumps(audit())
        if task == "MEDICAL_CONSULTATION_DRAFT":
            return json.dumps(answer(leading_explanation="Viêm xoang", explanation_details=[
                dict(name="Viêm xoang", why_it_fits="Đau trán.", what_is_missing_or_against="Chưa biết triệu chứng mũi.", evidence_ids=["c1"])]))
        if task == "REPAIR_MEDICAL_CONSULTATION_DRAFT":
            assert payload["quality_error"]["issues"]
            return json.dumps(answer())
        return json.dumps(evidence_review())
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert result.leading_explanation == "Nhận định do model cung cấp"
    assert "REPAIR_MEDICAL_CONSULTATION_DRAFT" in calls
    assert calls.count("REVIEW_MEDICAL_CONSULTATION_DRAFT") == 2


def test_repeated_semantic_rejection_never_gets_published():
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(
        critique=audit("REVISE", issues=["Chỉ tóm tắt, chưa có hành động phù hợp tài liệu."])))
    assert result.status == "FAILED" and result.draft_response is None


@pytest.mark.parametrize("corruption", ["unsupported", "missing", "duplicate", "unknown_source"])
def test_pass_label_cannot_override_failed_or_incomplete_claim_checks(corruption):
    critique = audit()
    check = next(c for c in critique["checks"] if c["claim_id"] == "recommendations:0")
    if corruption == "unsupported":
        check["supported"] = False
        check["reason"] = "Diagnostic text does not support this care action."
    elif corruption == "missing":
        critique["checks"].remove(check)
    elif corruption == "duplicate":
        critique["checks"].append(dict(check))
    else:
        check["evidence_ids"] = ["unknown"]
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(critique=critique))
    assert result.status == "FAILED" and result.draft_response is None
    if corruption == "unsupported":
        assert result.conclusion_review.decision == "REVISE"
    else:
        assert "conclusion_review_metadata_invalid" in result.error.message


def test_claim_audit_evidence_gap_calls_web_before_a_new_conclusion():
    calls = []
    class Service:
        def assess(self, *_args, **kwargs):
            web = kwargs.get("force_web", False)
            calls.append(web)
            result = rag()
            result.retrieval_source = "WEB" if web else "ATLAS"
            result.sources[0].source = "web.md" if web else "atlas.md"
            return result
    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT" and payload["documents"][0]["source"] == "atlas.md":
            return json.dumps(audit("REVISE", claims=payload["claims"],
                issues=["The diagnostic passage does not contain care guidance."],
                search_web_required=True, web_query="adult headache self care guideline"))
        return model_for()(payload, **kwargs)
    result = run_consultation(context(), rag_service=Service(), generate_json=provider)
    assert calls == [False, True]
    assert result.status == "READY_FOR_REVIEW"
    assert result.rag_sources[0].source == "web.md"


def test_claim_audit_does_not_repeat_web_search_when_web_evidence_is_insufficient():
    retrieved = rag()
    retrieved.retrieval_source = "WEB"
    critique = audit("REVISE", issues=["Missing actual care guidance."],
        search_web_required=True, web_query="adult headache self care guideline")
    result = evaluate_consultation(context(), rag=retrieved, generate_json=model_for(critique=critique))
    assert result.status == "HANDOFF_DOCTOR"
    assert not result.search_web_required and result.draft_response is None


@pytest.mark.parametrize("changes", [
    dict(working_assessment="Đau đầu nguyên phát lành tính."),
    dict(summary="Bệnh nhân nam/nữ 30 tuổi."),
])
def test_unsupported_reassurance_and_patient_findings_require_semantic_repair(changes):
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(
        draft=answer(**changes), critique=audit("REVISE", issues=["Unsupported certainty or patient finding."])))
    assert result.status == "FAILED" and result.draft_response is None


def test_negated_reassurance_is_not_rejected_by_a_keyword_filter():
    draft = answer(working_assessment="Chưa đủ căn cứ khẳng định lành tính; nhận định sơ bộ có giới hạn.")
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(draft=draft))
    assert result.status == "READY_FOR_REVIEW"
    assert result.working_assessment == draft["working_assessment"]


def test_audit_provider_failure_is_not_passed():
    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            raise TimeoutError()
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "FAILED"
    assert result.error.stage == "conclusion_review"
    assert result.evidence_review is not None
    assert result.rag_sources[0].chunk_id == "c1"


def test_danger_routes_without_provider_call():
    data = context()
    data.risk = RiskResult(assessment_status="ASSESSED", result="DANGEROUS", reason="Danger found",
        signals=[{"description": "Danger", "source": {"message_id": "m1", "source_text": "danger"}}])
    def provider(*_args, **_kwargs):
        raise AssertionError("Provider must not run")
    result = evaluate_consultation(data, generate_json=provider)
    assert result.status == "HANDOFF_DOCTOR" and result.doctor_handoff


def test_rag_requirement_is_requested_before_synthesis():
    retrieved = rag()
    retrieved.requirements = [Requirement(**requirement(), target_case_id="case1", source="RAG", blocking=True)]
    result = evaluate_consultation(context(), rag=retrieved, generate_json=model_for())
    assert result.status == "NEED_MORE_INFO"


def test_synthesis_question_case_is_bound_and_requires_retrieved_support():
    draft = dict(status="NEED_MORE_INFO", summary="Cần hỏi thêm.", requirements=[
        requirement() | dict(target_case_id="invented", source="AGENT_2", blocking=True)])
    result = evaluate_consultation(context(), rag=rag(), generate_json=model_for(draft=draft))
    assert result.status == "NEED_MORE_INFO"
    assert result.requirements[0].target_case_id == "case1"


def test_web_fallback_is_requested_only_for_evidence_gaps():
    calls = []
    class Service:
        def assess(self, *_args, **kwargs):
            web = kwargs.get("force_web", False)
            calls.append(web)
            if web:
                assert kwargs["query_override"] == "adult headache management guideline"
            retrieved = rag()
            retrieved.retrieval_source = "WEB" if web else "ATLAS"
            retrieved.sources[0].source = "web.md" if web else "atlas.md"
            return retrieved
    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE" and payload["retrieval_source"] == "ATLAS":
            return json.dumps(evidence_review("HANDOFF_DOCTOR", search_web_required=True,
                web_query="adult headache management guideline", supported_claims=[], evidence_type="INTAKE_GUIDANCE"))
        return model_for()(payload, **kwargs)
    result = run_consultation(context(), rag_service=Service(), generate_json=provider)
    assert calls == [False, True]
    assert result.status == "READY_FOR_REVIEW"
    assert result.rag_sources[0].source == "web.md"


def test_processing_failure_does_not_trigger_web_search():
    calls = []
    class Service:
        def assess(self, *_args, **kwargs):
            calls.append(kwargs.get("force_web", False))
            return rag()
    result = run_consultation(context(), rag_service=Service(), generate_json=lambda *_a, **_k: "{bad")
    assert result.status == "FAILED" and calls == [False]


def test_invalid_atlas_question_is_repaired_before_a_confirmed_source_gap_can_call_web():
    calls, atlas_reviews = [], []
    class Service:
        def assess(self, *_args, **kwargs):
            source = "WEB" if kwargs.get("force_web") else "ATLAS"
            calls.append(source)
            return rag().model_copy(update={"retrieval_source": source})

    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE" and payload["retrieval_source"] == "ATLAS":
            atlas_reviews.append(payload.get("validation_errors"))
            if len(atlas_reviews) == 1:
                question = requirement() | {"evidence_ids": ["unselected"]}
                return json.dumps(evidence_review("NEED_MORE_INFO", decision_criteria=[question]))
            return json.dumps(evidence_review("HANDOFF_DOCTOR", evidence_type="INSUFFICIENT",
                evidence_ids=[], supported_claims=[], decision_criteria=[],
                assessment_support=[], management_support=[]))
        return model_for()(payload, **kwargs)

    result = run_consultation(context(), rag_service=Service(), generate_json=provider)
    assert atlas_reviews == [None, "question_evidence_not_selected"]
    assert calls == ["ATLAS", "WEB"] and result.status == "READY_FOR_REVIEW"


def test_doctor_summary_does_not_force_a_patient_diagnosis():
    data = context()
    data.purpose = "DOCTOR_SUMMARY"
    draft = answer(leading_explanation=None, explanation_details=[], recommendations=[], recommendation_evidence={})
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(draft=draft))
    assert result.status == "READY_FOR_REVIEW" and result.purpose == "DOCTOR_SUMMARY"
    assert result.conclusion_review is None


def test_doctor_summary_keeps_unknown_measurements_and_conflicts_without_a_clinical_gate():
    from medical_chatbot.clinical.state_merger import PendingConflict
    data = context()
    data.purpose = "DOCTOR_SUMMARY"
    data.risk = RiskResult()
    case = data.clinical_state.cases[0]
    case.missing_information = [Requirement(key="temperature", target="clinical_data.vitals",
        target_case_id="case1", priority="HIGH", source="AGENT_2", blocking=True,
        status="UNAVAILABLE", reason="Người dùng chưa có nhiệt kế.")]
    data.conflicts = [PendingConflict(old_value="một ngày", reason="Chưa xác nhận thay đổi.", proposed=Fact(
        fact_id="pending1", field="present_illness.duration", key="duration", value="hai ngày", status="PRESENT",
        target_case_id="case1", source=dict(message_id="m1", source_text="từ hôm qua")))]
    result = evaluate_consultation(data)
    assert result.status == "READY_FOR_REVIEW" and result.doctor_handoff
    assert "Nhiệt độ: Chưa có dữ liệu." in result.uncertainties
    assert "một ngày" in result.draft_response and "hai ngày" in result.draft_response
    assert "Nguy cơ: chưa được đánh giá." in result.draft_response and result.risk_level is None
    assert case.clinical_data.vitals == {} and case.present_illness.duration == "một ngày"
    assert not result.requirements and not result.recommendations


@pytest.mark.parametrize("status", ["UNKNOWN", "DECLINED", "UNAVAILABLE"])
@pytest.mark.parametrize("blocks", [False, True])
def test_unverifiable_conflict_is_evaluated_from_evidence_without_reasking_or_choosing_a_value(status, blocks):
    from medical_chatbot.agents.safety.checker import check_consultation
    data = conflicted_context(status)
    original, retrieved, tasks = data.model_dump(), [], []
    class Service:
        def assess(self, conversation, *_args, **_kwargs):
            assert conversation.clinical_state.cases[0].present_illness.location is None
            retrieved.append(True)
            return rag()
    def provider(payload, **kwargs):
        tasks.append(payload["task"])
        if "input" in payload:
            patient = payload["input"]
            assert patient["clinical_state"]["cases"][0]["present_illness"]["location"] is None
            assert patient["conversation"]["clinical_state"] == patient["clinical_state"]
            assert patient["facts"] == []
        return model_for(conflict_answer(blocks))(payload, **kwargs)
    result = run_consultation(data, rag_service=Service(), generate_json=provider)
    assert retrieved == [True] and not result.requirements
    assert result.status == ("HANDOFF_DOCTOR" if blocks else "READY_FOR_REVIEW")
    assert result.doctor_handoff == blocks
    assert result.conflict_impacts[0].blocks_conclusion == blocks and result.conflict_input_hash
    if not blocks:
        assert check_consultation(data, result).decision == "PASS"
        assert "Chưa xác nhận được vị trí" in result.draft_response
        assert "REVIEW_MEDICAL_CONSULTATION_DRAFT" in tasks
    assert data.model_dump() == original  # Assessment never resolves a historical conflict.


@pytest.mark.parametrize("defect", ["omitted", "foreign", "duplicate", "bad_source", "blocking_ready", "no_limit"])
def test_invalid_conflict_assessment_repairs_once_then_fails_without_automatic_referral(defect):
    draft = conflict_answer()
    if defect == "omitted":
        draft["conflict_impacts"] = []
    elif defect == "foreign":
        draft["conflict_impacts"][0]["conflict_id"] = "other_conflict"
    elif defect == "duplicate":
        draft["conflict_impacts"] *= 2
    elif defect == "bad_source":
        draft["conflict_impacts"][0]["evidence_ids"] = ["old_location"]
    elif defect == "blocking_ready":
        draft["conflict_impacts"][0]["blocks_conclusion"] = True
    else:
        draft["uncertainties"] = []
    tasks = []
    def provider(payload, **kwargs):
        tasks.append(payload["task"])
        return model_for(draft)(payload, **kwargs)
    result = evaluate_consultation(conflicted_context(), rag=rag(), generate_json=provider)
    assert result.status == "FAILED" and result.error.retryable and not result.doctor_handoff
    assert tasks.count("MEDICAL_CONSULTATION_DRAFT") == 1
    assert tasks.count("REPAIR_MEDICAL_CONSULTATION_DRAFT") == 1
    assert "REVIEW_MEDICAL_CONSULTATION_DRAFT" not in tasks


def test_conflict_does_not_prevent_collecting_other_answerable_information():
    # An alias for the unavailable scalar cannot reopen it; severity remains askable.
    data = conflicted_context()
    data.clinical_state.cases[0].present_illness.severity = None
    review = evidence_review(decision_criteria=[requirement("new_location_key", "present_illness.location"),
                                               requirement("severity", "present_illness.severity")])
    result = evaluate_consultation(data, rag=rag(), generate_json=model_for(review=review))
    assert result.status == "NEED_MORE_INFO"
    assert [r.key for r in result.requirements] == ["severity"]


@pytest.mark.parametrize("field,key,old,new,container", [
    ("clinical_data.vitals", "temperature", 38, 39, {"temperature": 38, "pulse": 80}),
    ("present_illness.associated_symptoms", "nausea", "buồn nôn", "nôn", ["buồn nôn", "ho"]),
    ("medical_history.allergies", "penicillin", "penicillin", "amoxicillin", ["penicillin", "aspirin"]),
])
def test_disputed_item_is_masked_without_erasing_other_findings(field, key, old, new, container):
    from medical_chatbot.agents.consultation.evaluator import _patient_context
    data = conflicted_context()
    fact = data.facts[0].model_copy(update={"field": FactField(field),
        "key": key, "value": old, "target_case_id": None if field.startswith("medical_history") else "case1"})
    data.facts = [fact]
    data.conflicts[0].old_value = old
    data.conflicts[0].proposed = fact.model_copy(update={"fact_id": "pending", "value": new})
    parent, name = field.rsplit(".", 1)
    target = getattr(data.clinical_state, parent) if parent == "medical_history" else getattr(data.clinical_state.cases[0], parent)
    setattr(target, name, container)
    original = data.model_dump()
    masked = _patient_context(data)["clinical_state"]
    actual = masked[parent][name] if parent == "medical_history" else masked["cases"][0][parent][name]
    assert actual == ({"pulse": 80} if isinstance(container, dict) else container[1:])
    assert data.model_dump() == original


def test_unavailable_conflict_still_allows_atlas_then_web_evidence_fallback():
    data, retrieved = conflicted_context(), []
    class Service:
        def assess(self, conversation, *_args, **kwargs):
            assert conversation.clinical_state.cases[0].present_illness.location is None
            retrieved.append("WEB" if kwargs.get("force_web") else "ATLAS")
            return rag().model_copy(update={"retrieval_source": retrieved[-1]})
    def provider(payload, **kwargs):
        if payload["task"] == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE" and payload["retrieval_source"] == "ATLAS":
            return json.dumps(evidence_review(management_support=[], search_web_required=True))
        return model_for(conflict_answer())(payload, **kwargs)
    result = run_consultation(data, rag_service=Service(), generate_json=provider)
    assert retrieved == ["ATLAS", "WEB"] and result.status == "READY_FOR_REVIEW"


def test_pending_conflict_is_clarified_before_retrieval_and_conclusion():
    class Service:
        def assess(self, *_args, **_kwargs):
            pytest.fail("A pending answerable conflict must be clarified first")
    result = run_consultation(conflicted_context("MISSING"), rag_service=Service())
    assert result.status == "NEED_MORE_INFO" and result.requirements[0].target == "present_illness.location"


def test_conflict_from_another_case_does_not_block_or_mask_the_current_case():
    data = conflicted_context()
    data.clinical_state.cases.append(ClinicalCase(case_id="other", chief_complaint="ho"))
    data.conflicts[0].proposed.target_case_id = "other"
    data.conflicts[0].clarification_status = "MISSING"
    data.conflicts[0].answer_source = None
    def provider(payload, **kwargs):
        if "input" in payload:
            assert payload["input"]["clinical_state"]["cases"][0]["present_illness"]["location"] == "trán"
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(data, rag=rag(), generate_json=provider)
    from medical_chatbot.agents.safety.checker import check_consultation
    assert result.status == "READY_FOR_REVIEW" and check_consultation(data, result).decision == "PASS"


def test_semantic_review_repairs_a_conflict_reason_that_the_medical_source_does_not_support():
    draft, tasks = conflict_answer(), []
    draft["conflict_impacts"][0]["reason"] = "UNSUPPORTED justification"
    def provider(payload, **kwargs):
        tasks.append(payload["task"])
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            critique = audit(claims=payload["claims"])
            if payload["claims"]["conflict:pending"] == "UNSUPPORTED justification":
                check = next(c for c in critique["checks"] if c["claim_id"] == "conflict:pending")
                check.update(supported=False, reason="Source does not establish that this unknown is nonessential.")
            return json.dumps(critique)
        if payload["task"] == "REPAIR_MEDICAL_CONSULTATION_DRAFT":
            return json.dumps(conflict_answer())
        return model_for(draft)(payload, **kwargs)
    result = evaluate_consultation(conflicted_context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert tasks.count("REPAIR_MEDICAL_CONSULTATION_DRAFT") == 1
    assert result.conflict_impacts[0].reason != "UNSUPPORTED justification"


def test_doctor_summary_still_collects_answerable_core_information_first():
    data = context()
    data.purpose = "DOCTOR_SUMMARY"
    data.clinical_state.cases[0].missing_information = [Requirement(key="duration",
        target="present_illness.duration", target_case_id="case1", priority="HIGH", source="CORE",
        blocking=True, reason="Thời gian kéo dài?")]
    data.clinical_state.cases[0].present_illness.duration = None
    result = evaluate_consultation(data)
    assert result.status == "NEED_MORE_INFO" and result.requirements[0].key == "duration"


def test_reviewer_receives_headings_as_presentation_and_original_patient_sources():
    from medical_chatbot.agents.consultation.evaluator import CONCLUSION_REVIEW_PROMPT
    calls = []
    def provider(payload, **kwargs):
        calls.append(payload["task"])
        if payload["task"] == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            assert "Nhận định sơ bộ:\n" in payload["draft"]["draft_response"]
            assert "presentation labels" in CONCLUSION_REVIEW_PROMPT
            assert payload["patient_evidence_ids"] == ["m1"]
        return model_for()(payload, **kwargs)
    result = evaluate_consultation(context(), rag=rag(), generate_json=provider)
    assert result.status == "READY_FOR_REVIEW"
    assert calls.count("MEDICAL_CONSULTATION_DRAFT") == 1
