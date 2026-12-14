import pytest
from pydantic import ValidationError
from medical_chatbot.clinical.state_merger import update_clinical_state
from medical_chatbot.schemas.clinical_state import ClinicalCase, ClinicalState
from medical_chatbot.schemas.conversation import Message
from medical_chatbot.schemas.outputs import InputProcessorOutput
from datetime import datetime
from medical_chatbot.clinical.case_manager import (
    DoctorContext, prepare_doctor_handoff, confirm_doctor_handoff,
)
from medical_chatbot.schemas.clinical_state import DoctorHandoffContent
from medical_chatbot.schemas.conversation import Conversation
from medical_chatbot.requirements.engine import evaluate_requirements, record_unavailable_answer, mark_question_sent
from medical_chatbot.schemas.facts import Fact
from medical_chatbot.schemas.requirements import Requirement
from medical_chatbot.schemas.risk import RiskResult
from medical_chatbot.requirements.satisfaction import CORE_FIELDS


def run(state=None, text="headache for two days", field="present_illness.duration",
        value="two days", status="PRESENT", change="NONE", resolution="OLD_CASE",
        facts=(), conflicts=(), source=None, key="duration", timestamp="2026-10-30T10:00:00+07:00"):
    state = state if state is not None else ClinicalState(cases=[ClinicalCase(case_id="c1")])
    proposal = dict(field=field, key=key, value=value, status=status,
                    change_type=change, source=source or dict(message_id="m1", source_text=text))
    case_result = dict(resolution=resolution)
    if resolution == "OLD_CASE":
        case_result["target_case_id"] = "c1"
    if resolution == "NEW_CASE":
        case_result["new_problem"] = "headache"
    output = InputProcessorOutput.model_validate(dict(case_result=case_result,
        **{"patient_facts" if field.startswith(("patient_info.", "medical_history.")) else "case_facts": [proposal]}))
    message = Message(message_id="m1", role="USER", content=text, timestamp=timestamp)
    return update_clinical_state(state, message, output, facts=facts, conflicts=conflicts)


def test_update_is_pure_and_creates_new_case_with_source():
    before = ClinicalState()
    result = run(before, resolution="NEW_CASE")
    assert before.cases == []
    case = result.state.cases[0]
    assert case.chief_complaint == "headache"
    assert case.present_illness.duration == "two days"
    assert result.state.current_case_id == case.case_id
    assert all(f.target_case_id == case.case_id for f in result.facts)


def test_reported_pain_migration_and_scores_preserve_actual_temperature():
    import json
    from medical_chatbot.agents.intake.input_processor import process_input

    old = run(field="present_illness.location", key="location", value="quanh rốn", text="Đau quanh rốn.")
    old.state.cases[0].clinical_data.vitals = {"temperature": "37,8 °C"}
    text = ("Ban đầu đau quanh rốn, khoảng 3/10. Giờ đau liên tục ở bụng dưới bên phải, khoảng 8/10. "
            "Tôi chưa đo nhiệt độ lại.")
    message = Message(message_id="new", role="USER", content=text, timestamp=datetime.fromisoformat("2026-10-30T11:00:00+07:00"))
    output = process_input(Conversation(conversation_id="conv_test", patient_id="test", clinical_state=old.state),
        message, generate_json=lambda _: json.dumps({
            "case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"},
            "facts": [
                {"field": "present_illness.location", "key": "location", "value": "bụng dưới bên phải", "status": "PRESENT",
                 "source": {"message_id": "new", "source_text": "bụng dưới bên phải"}},
                {"field": "clinical_data.vitals", "key": "temperature", "value": None, "status": "ABSENT",
                 "source": {"message_id": "new", "source_text": "chưa đo nhiệt độ lại"}},
            ],
        }))
    result = update_clinical_state(old.state, message, output, facts=old.facts)
    case = result.state.cases[0]
    assert not result.conflicts
    assert case.present_illness.location == "bụng dưới bên phải"
    assert case.present_illness.severity == "8/10 (ban đầu 3/10)"
    assert case.progress_history[0].type == "TEMPORAL_CHANGE"
    assert case.progress_history[0].old_value == "quanh rốn"
    assert case.clinical_data.vitals["temperature"] == "37,8 °C"
    contradicted = run(old.state, field="present_illness.location", key="location", value="bụng dưới bên phải",
        text="Ban đầu đau quanh rốn. Giờ đau vùng ngực, không đau bụng dưới bên phải.", facts=old.facts)
    assert len(contradicted.conflicts) == 1


def test_unknown_case_does_not_receive_facts():
    result = run(resolution="UNCERTAIN")
    assert len(result.pending) == 1
    assert result.state.cases[0].present_illness.duration is None
    assert result.facts == []


def test_foreign_case_rejected_without_mutation():
    state = ClinicalState()
    with pytest.raises(ValueError, match="does not belong"):
        run(state)
    assert state.cases == []


def test_wrong_source_is_rejected_without_creating_case():
    result = run(ClinicalState(), resolution="NEW_CASE", source=dict(message_id="other", source_text="headache"))
    assert len(result.rejected) == 1
    assert result.state.cases == []


def test_patient_update_does_not_require_case():
    result = run(ClinicalState(), field="patient_info.age", value=30, resolution="UNCERTAIN")
    assert result.state.patient_info.age == 30
    assert result.facts[0].target_case_id is None


def test_list_dedup_and_explicit_denial():
    first = run(field="present_illness.associated_symptoms", key="fever", value="fever")
    second = run(first.state, field="present_illness.associated_symptoms", key="fever", value="fever", facts=first.facts)
    assert second.state.cases[0].present_illness.associated_symptoms == ["fever"]
    denied = run(second.state, field="present_illness.associated_symptoms", key="fever", value=None,
                 status="ABSENT", change="TEMPORAL_CHANGE", text="now no fever", facts=second.facts)
    assert denied.state.cases[0].present_illness.associated_symptoms == []
    assert denied.facts[-1].status == "ABSENT"
    assert denied.state.cases[0].progress_history[-1].old_value == "fever"


def test_uncertainty_never_becomes_confirmed_value():
    result = run(status="UNCERTAIN")
    assert result.state.cases[0].present_illness.duration is None
    assert len(result.pending) == 1


def test_ambiguous_change_keeps_value_and_can_be_clarified():
    first = run()
    second = run(first.state, value="three days", facts=first.facts)
    assert second.state.cases[0].present_illness.duration == "two days"
    assert len(second.conflicts) == 1
    resolved = run(second.state, value="three days", text="correction: three days",
                   change="CORRECTION", facts=second.facts, conflicts=second.conflicts)
    assert resolved.state.cases[0].present_illness.duration == "three days"
    assert resolved.conflicts == []


def test_equivalent_course_keeps_source_and_worsening_still_needs_clarification():
    field = "present_illness.course"
    earlier = "nhìn chung không thay đổi"
    first = run(field=field, text=earlier, value=earlier)
    restated = "Tình trạng hiện chưa thay đổi sau khi bác sĩ trao đổi."
    second = run(first.state, field=field, text=restated, value=restated, facts=first.facts)
    assert not second.conflicts and second.facts == first.facts
    different = run(second.state, field=field, text="Đau nặng lên", value="Đau nặng lên", facts=second.facts)
    assert different.state.cases[0].present_illness.course == earlier and len(different.conflicts) == 1


def test_denial_of_worst_pain_does_not_replace_recorded_severity():
    field = "present_illness.severity"
    first = run(field=field, text="Đau nhẹ", value="nhẹ")
    text = "không phải cơn đau nặng nhất từng có"
    result = run(first.state, field=field, text=text, value=text, facts=first.facts)
    assert not result.conflicts and result.facts == first.facts
    assert result.state.cases[0].present_illness.severity == "nhẹ"


@pytest.mark.parametrize("timestamp, compatible", [
    ("2026-10-30T10:02:00+07:00", True),
    ("2026-10-30T10:40:00+07:00", False),
])
def test_recent_onset_refinement_requires_compatible_message_times(timestamp, compatible):
    field = "present_illness.onset"
    first = run(field=field, text="Tôi vừa bị đau đầu", value="vừa bị")
    detail = "cách đây khoảng mười phút"
    result = run(first.state, field=field, text=detail, value=detail, facts=first.facts, timestamp=timestamp)
    case = result.state.cases[0]
    assert case.present_illness.onset == (detail if compatible else "vừa bị")
    assert bool(result.conflicts) != compatible
    assert not case.progress_history
    if compatible:
        assert result.facts[0] == first.facts[0] and result.facts[1].source.source_text == detail


def test_change_flag_alone_is_not_evidence():
    first = run()
    second = run(first.state, value="three days", change="CORRECTION", facts=first.facts)
    assert len(second.conflicts) == 1


def test_scalar_conflict_cannot_be_bypassed_with_different_key():
    first = run()
    second = run(first.state, value="three days", key="another_key", facts=first.facts)
    assert len(second.conflicts) == 1


def test_vitals_merge_by_key():
    first = run(field="clinical_data.vitals", key="temperature", value=38.5)
    second = run(first.state, field="clinical_data.vitals", key="pulse", value=80, facts=first.facts)
    assert second.state.cases[0].clinical_data.vitals == {"temperature": 38.5, "pulse": 80}


def test_untracked_list_denial_requires_clarification():
    state = ClinicalState(cases=[ClinicalCase(case_id="c1", present_illness={"associated_symptoms": ["fever"]})])
    result = run(state, field="present_illness.associated_symptoms", key="fever", value=None, status="ABSENT")
    assert result.state.cases[0].present_illness.associated_symptoms == ["fever"]
    assert len(result.conflicts) == 1


@pytest.mark.parametrize("field,present,denied", [
    ("present_illness.associated_symptoms", "cough", "fever"),
    ("present_illness.aggravating_factors", "stress", "walking"),
    ("present_illness.relieving_factors", "rest", "medication"),
])
def test_distinct_list_denial_preserves_known_positive_item(field, present, denied):
    first = run(field=field, key=present, value=present)
    result = run(first.state, field=field, key=denied, value=None,
                 status="ABSENT", facts=first.facts)
    assert not result.conflicts
    assert getattr(result.state.cases[0].present_illness, field.rsplit(".", 1)[-1]) == [present]
    assert result.facts[-1].key == denied
    assert result.facts[-1].status == "ABSENT"


def test_blanket_denial_does_not_silently_contradict_known_list_items():
    first = run(field="present_illness.aggravating_factors", key="stress", value="stress")
    result = run(first.state, field="present_illness.aggravating_factors",
                 key="aggravating_factors", value=None, status="ABSENT", facts=first.facts)
    assert result.state.cases[0].present_illness.aggravating_factors == ["stress"]
    assert len(result.conflicts) == 1


@pytest.mark.parametrize("value", [{"workflow": "PASS"}, ["nested"]])
def test_open_data_cannot_carry_nested_patches(value):
    result = run(field="clinical_data.other", key="misc", value=value)
    assert len(result.rejected) == 1
    assert result.state.cases[0].clinical_data.other == []


def test_extractor_cannot_write_workflow():
    with pytest.raises(ValidationError):
        run(field="workflow.next_action", value="PASS_TO_AGENT_2")


def test_reopens_case_preserves_doctor_and_invalidates_old_safe():
    state = ClinicalState(cases=[ClinicalCase(case_id="c1", status="RESOLVED", response_mode="DOCTOR_ACTIVE",
        risk_assessment={"level": "SAFE"})])
    result = run(state)
    case = result.state.cases[0]
    assert case.status == "ACTIVE"
    assert case.response_mode == "DOCTOR_ACTIVE"
    assert case.risk_assessment.level == "NOT_ASSESSED"
    assert state.cases[0].status == "RESOLVED"


def test_dangerous_is_never_downgraded():
    state = ClinicalState(cases=[ClinicalCase(case_id="c1", risk_assessment={"level": "DANGEROUS", "danger_signs": ["signal"]})])
    assert run(state).state.cases[0].risk_assessment.level == "DANGEROUS"


# Doctor review/handoff tests share this existing clinical test module.


def doctor_review():
    conversation = Conversation(
        conversation_id="conv1", patient_id="patient1",
        clinical_state=ClinicalState(cases=[ClinicalCase(
            case_id="c1", response_mode="DOCTOR_ACTIVE",
            workflow={"status": "WAITING_DOCTOR", "next_action": "HANDOFF_DOCTOR"})]),
        messages=[Message(message_id="doctor1", role="DOCTOR", content="Please monitor symptoms.",
                          timestamp="2026-11-02T10:00:00+07:00", case_ids=["c1"])],
    )
    doctor = DoctorContext(doctor_id="d1")
    draft = prepare_doctor_handoff(conversation, "c1", doctor)
    return conversation, doctor, draft


def confirm(conversation, doctor, draft, action="RETURN_TO_AI", **changes):
    return confirm_doctor_handoff(
        conversation, draft, DoctorHandoffContent(summary="Doctor reviewed summary", follow_up="Ask about changes"),
        doctor, action=action,
        confirmed_at=changes.get("confirmed_at", datetime.fromisoformat("2026-11-02T11:00:00+07:00")),
    )


def test_prepare_draft_does_not_change_official_state():
    conversation, doctor, draft = doctor_review()
    case = conversation.clinical_state.cases[0]
    assert case.doctor_handoff is None
    assert case.response_mode == "DOCTOR_ACTIVE"
    assert draft.content.summary == "Please monitor symptoms."
    draft.content.summary = "Edited draft"
    assert case.doctor_handoff is None
    assert conversation.messages[0].content == "Please monitor symptoms."


@pytest.mark.parametrize("action,status,workflow", [
    ("RETURN_TO_AI", "ACTIVE", "COLLECTING"), ("CLOSE_CASE", "RESOLVED", "COMPLETED"),
])
def test_confirm_saves_reviewed_content_and_changes_mode(action, status, workflow):
    original, doctor, draft = doctor_review()
    result = confirm(original, doctor, draft, action)
    case = result.clinical_state.cases[0]
    assert case.doctor_handoff.summary == "Doctor reviewed summary"
    assert case.doctor_handoff.follow_up == "Ask about changes"
    assert case.doctor_handoff.doctor_id == "d1"
    assert case.doctor_handoff.source_message_ids == ["doctor1"]
    assert case.response_mode == "AI_ACTIVE"
    assert case.status == status
    assert case.workflow.status == workflow
    assert case.workflow.next_action is None
    assert result.messages[-1].role == "SYSTEM"
    assert all(m.role != "AI" for m in result.messages)
    assert original.clinical_state.cases[0].doctor_handoff is None
    assert original.clinical_state.cases[0].response_mode == "DOCTOR_ACTIVE"


@pytest.mark.parametrize("change", ["new_message", "edited_message", "state"])
def test_stale_review_requires_refresh(change):
    conversation, doctor, draft = doctor_review()
    if change == "new_message":
        conversation.messages.append(Message(message_id="new", role="USER", content="New symptom",
            timestamp="2026-11-02T10:30:00+07:00", case_ids=["c1"]))
    elif change == "edited_message":
        conversation.messages[0].content = "Updated instructions"
    else:
        conversation.clinical_state.patient_info.age = 40
    with pytest.raises(ValueError, match="changed"):
        confirm(conversation, doctor, draft)
    assert conversation.clinical_state.cases[0].response_mode == "DOCTOR_ACTIVE"


def test_wrong_doctor_cannot_confirm_someone_elses_draft():
    conversation, doctor, draft = doctor_review()
    for actor in [DoctorContext(doctor_id="d2")]:
        with pytest.raises(PermissionError):
            confirm(conversation, actor, draft)


def test_handoff_requires_doctor_mode_and_doctor_messages():
    conversation, doctor, draft = doctor_review()
    conversation.messages = []
    with pytest.raises(ValueError, match="No doctor"):
        prepare_doctor_handoff(conversation, "c1", doctor)
    conversation.clinical_state.cases[0].response_mode = "AI_ACTIVE"
    with pytest.raises(ValueError, match="doctor control"):
        prepare_doctor_handoff(conversation, "c1", doctor)


@pytest.mark.parametrize("action,time", [
    ("INVALID", "2026-11-02T11:00:00+07:00"),
    ("RETURN_TO_AI", "2026-11-02T11:00:00"),
    ("RETURN_TO_AI", "2026-11-02T09:00:00+07:00"),
])
def test_invalid_confirmation_leaves_original_unchanged(action, time):
    conversation, doctor, draft = doctor_review()
    with pytest.raises(ValueError):
        confirm(conversation, doctor, draft, action, confirmed_at=datetime.fromisoformat(time))
    assert conversation.clinical_state.cases[0].doctor_handoff is None


def test_confirmation_cannot_be_replayed_and_preserves_danger():
    conversation, doctor, _ = doctor_review()
    conversation.clinical_state.cases[0].risk_assessment.level = "DANGEROUS"
    conversation.clinical_state.cases[0].risk_assessment.danger_signs = ["Existing signal"]
    draft = prepare_doctor_handoff(conversation, "c1", doctor)
    result = confirm(conversation, doctor, draft)
    assert result.clinical_state.cases[0].risk_assessment.level == "DANGEROUS"
    with pytest.raises(ValueError):
        confirm(result, doctor, draft)


def test_handoff_cannot_reference_user_messages():
    conversation, doctor, draft = doctor_review()
    result = confirm(conversation, doctor, draft)
    result.messages[0].role = "USER"
    with pytest.raises(ValidationError):
        Conversation.model_validate(result.model_dump())




def intake_state(complete=False):
    case = ClinicalCase(case_id="c1", chief_complaint="headache")
    if complete:
        case.present_illness.onset = "yesterday"
        case.present_illness.duration = "one day"
        case.present_illness.course = "unchanged"
        case.present_illness.location = "forehead"
        for key, target in (
            ("associated_symptoms", "present_illness.associated_symptoms"),
            ("aggravating_factors", "present_illness.aggravating_factors"),
            ("relieving_factors", "present_illness.relieving_factors"),
        ):
            case.missing_information.append(Requirement(
                key=key, target=target, target_case_id="c1", priority="HIGH",
                source="CORE", reason="Explicitly unable to provide in test", blocking=True,
                status="UNKNOWN",
            ))
    return ClinicalState(current_case_id="c1", cases=[case])


def extra(key="fever", priority="HIGH", blocking=True, **changes):
    return Requirement.model_validate(dict(key=key, target="present_illness.associated_symptoms",
        target_case_id="c1", source="COMPLAINT", reason="Clarify symptom", priority=priority,
        blocking=blocking) | changes)


def symptom_fact(key="fever", status="ABSENT", value=None, case_id="c1"):
    return Fact(fact_id=key, field="present_illness.associated_symptoms", key=key,
        status=status, value=value, target_case_id=case_id,
        source=dict(message_id="m", source_text="No fever"))


def test_character_and_severity_are_not_core_intake_requirements():
    assert "character" not in CORE_FIELDS
    assert "severity" not in CORE_FIELDS
    assert {"location", "associated_symptoms", "aggravating_factors", "relieving_factors"} <= CORE_FIELDS.keys()


def test_engine_partial_answers_clarifies_missing_items_without_handoff():
    state = intake_state()
    first = evaluate_requirements(state)
    assert [r.key for r in first.selected] == ["onset", "duration"]
    assert state.cases[0].missing_information == []
    first = mark_question_sent(first, "Test question")
    first.state.cases[0].present_illness.onset = "yesterday"
    second = evaluate_requirements(first.state)
    assert [r.key for r in second.selected] == ["duration"]
    second = mark_question_sent(second, "Test question")
    third = evaluate_requirements(second.state)
    assert third.status == "ASK_MORE"
    assert {r.key for r in third.selected} == {"duration"}
    assert third.question is None
    assert {r.key for r in third.state.cases[0].missing_information} == {
        "duration", "course", "location", "associated_symptoms",
        "aggravating_factors", "relieving_factors",
    }


def test_critical_tier_blocks_high_even_when_already_asked():
    first = evaluate_requirements(intake_state(), additional=[extra(priority="CRITICAL")])
    assert [r.key for r in first.selected] == ["fever"]
    first = mark_question_sent(first, "Test question")
    second = evaluate_requirements(first.state)
    assert second.status == "ASK_MORE"
    assert [r.key for r in second.selected] == ["fever"]


def test_same_target_requires_distinct_semantic_keys_and_denial_counts():
    result = evaluate_requirements(intake_state(True),
        additional=[extra(), extra(key="cough")], facts=[symptom_fact()])
    assert [r.key for r in result.selected] == ["cough"]


def test_nonempty_list_is_not_answer_to_every_symptom():
    state = intake_state(True)
    state.cases[0].present_illness.associated_symptoms = ["cough"]
    result = evaluate_requirements(state, additional=[extra()])
    assert [r.key for r in result.selected] == ["fever"]


@pytest.mark.parametrize("key", ["associated_symptoms", "aggravating_factors", "relieving_factors"])
def test_known_list_item_answers_general_intake_requirement(key):
    state = intake_state(True)
    setattr(state.cases[0].present_illness, key, ["known item"])
    result = evaluate_requirements(state)
    assert key not in {r.key for r in result.state.cases[0].missing_information}
    assert result.status == "READY_FOR_REVIEW"


def test_denying_one_symptom_does_not_answer_general_symptom_question():
    state = intake_state(True)
    next(r for r in state.cases[0].missing_information
         if r.key == "associated_symptoms").status = "MISSING"
    result = evaluate_requirements(state, facts=[symptom_fact()])
    assert [r.key for r in result.selected] == ["associated_symptoms"]


def test_foreign_fact_does_not_satisfy_requirement():
    result = evaluate_requirements(intake_state(True), additional=[extra()],
        facts=[symptom_fact(case_id="other")])
    assert result.status == "ASK_MORE"


def test_uncertain_fact_does_not_satisfy_requirement():
    result = evaluate_requirements(intake_state(True), additional=[extra()],
        facts=[symptom_fact(status="UNCERTAIN")])
    assert result.status == "ASK_MORE"


@pytest.mark.parametrize("status", ["UNKNOWN", "DECLINED", "UNAVAILABLE"])
def test_unanswerable_item_is_skipped_while_other_information_is_collected(status):
    first = evaluate_requirements(intake_state())
    updated = record_unavailable_answer(first.state, "c1", "onset", status)
    result = evaluate_requirements(updated)
    assert result.status == "ASK_MORE"
    assert "onset" not in [r.key for r in result.selected]
    assert result.question is None
    assert first.state.cases[0].missing_information[0].status == "MISSING"


def test_optional_and_nonapplicable_requirements_do_not_block():
    result = evaluate_requirements(intake_state(True), additional=[
        extra(priority="OPTIONAL", blocking=False), extra(key="cough", applicable=False)])
    assert result.status == "READY_FOR_REVIEW"
    assert result.question is None


def test_safe_is_not_inferred_and_even_safe_is_not_pass():
    state = intake_state(True)
    state.cases[0].risk_assessment.level = "SAFE"
    assert evaluate_requirements(state).status == "READY_FOR_REVIEW"
    safe = RiskResult(assessment_status="ASSESSED", result="SAFE", reason="External assessment")
    assert evaluate_requirements(state, risk=safe).status == "READY_FOR_REVIEW"


def test_engine_does_not_convert_technical_risk_failure_into_referral():
    risk = RiskResult(assessment_status="FAILED", error=dict(stage="risk", code="TIMEOUT", message="Timeout"))
    assert evaluate_requirements(intake_state(), risk=risk).status == "ASK_MORE"


def test_danger_blocks_routine_questions():
    state = intake_state()
    state.cases[0].risk_assessment.level = "DANGEROUS"
    state.cases[0].risk_assessment.danger_signs = ["signal"]
    assert evaluate_requirements(state).status == "HANDOFF_DOCTOR"


def test_doctor_mode_suppresses_questions_without_changing_mode():
    state = intake_state()
    state.cases[0].response_mode = "DOCTOR_ACTIVE"
    result = evaluate_requirements(state)
    assert result.status == "NO_REPLY"
    assert result.question is None
    assert result.state.cases[0].response_mode == "DOCTOR_ACTIVE"


def test_case_clarification_precedes_requirements():
    assert evaluate_requirements(ClinicalState()).status == "CLARIFY_CASE"
    assert evaluate_requirements(intake_state(), case_uncertain=True).status == "CLARIFY_CASE"


def test_conflict_clarification_precedes_requirements():
    merged = run()
    conflicting = run(merged.state, value="three days", facts=merged.facts)
    conflicting.state.current_case_id = "c1"
    result = evaluate_requirements(conflicting.state, conflicts=conflicting.conflicts)
    assert result.status == "CLARIFY_CONFLICT"
    assert result.selected == []


def conflict_context():
    accepted = run(field="present_illness.location", key="location", value="trán", text="đau ở trán")
    changed = run(accepted.state, field="present_illness.location", key="location", value="gáy",
                  text="đau ở gáy", facts=accepted.facts)
    conversation, message = extraction_context()
    conversation.clinical_state = changed.state
    conversation.clinical_state.current_case_id = "c1"
    conversation.clinical_state.cases[0].chief_complaint = "đau đầu"
    intake = evaluate_requirements(changed.state, conflicts=changed.conflicts)
    conversation.messages = [
        Message(message_id="m1", role="USER", content="đau ở trán; đau ở gáy", case_ids=["c1"],
                timestamp=accepted.facts[0].observed_at),
        make_question_message(intake, "Đau cả hai nơi, chuyển vị trí hay muốn sửa lại?",
            message_id="q1", timestamp=conversation.messages[0].timestamp)]
    return conversation, message, changed


@pytest.mark.parametrize("action,text,value", [
    ("KEEP_EXISTING", "Thông tin đầu tiên đúng, đau ở trán.", None),
    ("CORRECTION", "Ý tôi là đau ở gáy.", "gáy"),
    ("CORRECTION", "Tôi đau ở cả trán và gáy.", "trán và gáy"),
    ("TEMPORAL_CHANGE", "Cơn đau đã chuyển từ trán sang gáy.", "gáy"),
    ("UNKNOWN", "Tôi không nhớ rõ.", None),
    ("DECLINED", "Tôi không muốn xác nhận thông tin đó.", None),
    ("UNAVAILABLE", "Tôi chưa thể kiểm tra lại thông tin này.", None),
])
def test_scoped_conflict_answer_updates_only_confirmed_information(action, text, value):
    conversation, message, prior = conflict_context()
    message.content = text + " Tôi 30 tuổi."
    before = conversation.model_dump()
    source = dict(message_id=message.message_id, source_text=text)
    raw = dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[
        dict(field="patient_info.age", key="age", status="PRESENT", value=30,
             source=dict(message_id=message.message_id, source_text="Tôi 30 tuổi"))],
        conflict_answers=[dict(conflict_id=prior.conflicts[0].proposed.fact_id, action=action, source=source)])
    if value:
        raw["facts"].append(dict(field="present_illness.location", key="location", status="PRESENT",
                                 value=value, source=source, change_type=action))
    extracted = process_input(conversation, message, conflicts=prior.conflicts, generate_json=lambda _: json.dumps(raw))
    merged = update_clinical_state(conversation.clinical_state, message, extracted,
        facts=prior.facts, conflicts=prior.conflicts, asked_conflicts=conversation.messages[-1].asked_conflicts)
    assert conversation.model_dump() == before and merged.state.patient_info.age == 30
    assert merged.facts[0] == prior.facts[0]
    assert merged.state.cases[0].present_illness.location == (value or "trán")
    if action in {"UNKNOWN", "DECLINED", "UNAVAILABLE"}:
        assert merged.conflicts[0].clarification_status == action
        assert merged.conflicts[0].answer_source.source_text == text
        next_question = evaluate_requirements(merged.state, facts=merged.facts, conflicts=merged.conflicts)
        assert next_question.status == "ASK_MORE" and not next_question.conflict_ids
        assert all(r.target.value != "present_illness.location" for r in next_question.selected)
        assert next(r for r in next_question.state.cases[0].missing_information if r.key == "location").status == action
    else:
        assert not merged.conflicts
        if value:
            event = merged.state.cases[0].progress_history[-1]
            assert (event.old_value, event.new_value, event.type) == ("trán", value, action)
            assert merged.facts[-1].source.source_text == text
        else:
            assert not merged.state.cases[0].progress_history


@pytest.mark.parametrize("defect", ["unasked", "duplicate", "source_id", "source_text", "wrong_case",
                                     "missing_fact", "wrong_fact", "different_source"])
def test_conflict_confirmation_rejects_unrelated_or_forged_metadata(defect):
    conversation, message, prior = conflict_context()
    message.content = "Ý tôi là đau ở gáy. Tôi đau nhẹ."
    source = dict(message_id=message.message_id, source_text=message.content)
    answer = dict(conflict_id=prior.conflicts[0].proposed.fact_id, action="CORRECTION", source=source.copy())
    fact = dict(field="present_illness.location", key="location", value="gáy", status="PRESENT",
                source=source.copy(), change_type="CORRECTION")
    raw = dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[fact], conflict_answers=[answer])
    if defect == "unasked":
        conversation.messages[-1].asked_conflicts = []
    elif defect == "duplicate":
        raw["conflict_answers"].append(answer.copy())
    elif defect == "source_id":
        answer["source"]["message_id"] = "q1"
    elif defect == "source_text":
        answer["source"]["source_text"] = "invented confirmation"
    elif defect == "wrong_case":
        raw["case_result"]["target_case_id"] = "another_case"
    elif defect == "missing_fact":
        raw["facts"] = []
    elif defect == "wrong_fact":
        fact.update(field="present_illness.severity", key="severity", value="nhẹ")
    elif defect == "different_source":
        fact["source"]["source_text"] = "đau ở gáy"
    before = conversation.model_dump()
    with pytest.raises(InputProcessingError):
        process_input(conversation, message, conflicts=prior.conflicts, generate_json=lambda _: json.dumps(raw))
    assert conversation.model_dump() == before


def test_keep_existing_resolves_only_the_asked_conflict_and_rejects_stale_state():
    conversation, message, prior = conflict_context()
    second = prior.conflicts[0].model_copy(deep=True)
    second.proposed.fact_id = "another_proposal"
    second.proposed.value = "thái dương"
    conflicts = [*prior.conflicts, second]
    message.content = "Thông tin đầu tiên đúng."
    extracted = InputProcessorOutput(case_result=dict(resolution="OLD_CASE", target_case_id="c1"),
        conflict_answers=[dict(conflict_id=prior.conflicts[0].proposed.fact_id, action="KEEP_EXISTING",
            source=dict(message_id=message.message_id, source_text=message.content))])
    result = update_clinical_state(conversation.clinical_state, message, extracted,
        conflicts=conflicts, facts=prior.facts, asked_conflicts=conversation.messages[-1].asked_conflicts)
    assert result.conflicts == [second] and result.facts == prior.facts
    conversation.clinical_state.cases[0].present_illness.location = "bụng"
    with pytest.raises(ValueError, match="stale"):
        update_clinical_state(conversation.clinical_state, message, extracted,
            conflicts=conflicts, facts=prior.facts, asked_conflicts=conversation.messages[-1].asked_conflicts)


def test_conflict_answer_format_is_repaired_with_the_same_question_context(monkeypatch):
    from medical_chatbot.agents.intake import input_processor
    conversation, message, prior = conflict_context()
    message.content = "Ý tôi là đau ở gáy."
    source = dict(message_id=message.message_id, source_text=message.content)
    response = dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[dict(
        field="present_illness.location", key="location", value="gáy", status="PRESENT",
        change_type="CORRECTION", source=source)], conflict_answers=[dict(
            conflict_id="not_asked", action="CORRECTION", source=source)])
    calls = []
    def provider(payload, **kwargs):
        calls.append(payload)
        asked = payload["last_question"]["asked_conflicts"]
        assert asked == [prior.conflicts[0].proposed.fact_id]
        if len(calls) > 1:
            assert payload["validation_errors"][0]["type"] == "unasked_conflict_answer"
            response["conflict_answers"][0]["conflict_id"] = asked[0]
        return json.dumps(response)
    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    result = process_input(conversation, message, conflicts=prior.conflicts)
    assert len(calls) == 2 and result.conflict_answers[0].conflict_id == prior.conflicts[0].proposed.fact_id


def test_conflict_metadata_is_optional_for_old_sessions_and_role_and_source_scoped():
    conversation, message, prior = conflict_context()
    old = prior.conflicts[0].model_dump(exclude={"clarification_status", "answer_source"})
    from medical_chatbot.clinical.state_merger import PendingConflict
    assert PendingConflict.model_validate(old).clarification_status == "MISSING"
    with pytest.raises(ValidationError):
        PendingConflict.model_validate(old | {"clarification_status": "UNKNOWN"})
    assert Message.model_validate(message.model_dump(exclude={"asked_conflicts", "conflict_answers"})).asked_conflicts == []
    with pytest.raises(ValidationError):
        Message.model_validate(message.model_dump() | {"asked_conflicts": ["id"]})
    answer = dict(conflict_id="id", action="UNKNOWN", source=dict(message_id="different", source_text="two days"))
    with pytest.raises(ValidationError):
        Message.model_validate(message.model_dump() | {"conflict_answers": [answer]})
    question = conversation.messages[-1]
    with pytest.raises(ValidationError):
        Message.model_validate(question.model_dump() | {"asked_conflicts": ["id", "id"]})


@pytest.mark.parametrize("field,key,old,new,action", [
    ("patient_info.age", "age", 30, 31, "CORRECTION"),
    ("clinical_data.vitals", "temperature", 38, 39, "TEMPORAL_CHANGE"),
])
def test_scoped_clarification_preserves_patient_and_vital_provenance(field, key, old, new, action):
    accepted = run(field=field, key=key, value=old, text=str(old))
    pending = run(accepted.state, field=field, key=key, value=new, text=str(new), facts=accepted.facts)
    conversation, message = extraction_context()
    message.content = (f"Lần đo sau là {new}." if action == "TEMPORAL_CHANGE" else f"Ý tôi là {new} tuổi.")
    source = dict(message_id=message.message_id, source_text=message.content)
    cid = pending.conflicts[0].proposed.fact_id
    raw = InputProcessorOutput(case_result=dict(resolution="OLD_CASE", target_case_id="c1"),
        **{"patient_facts" if field.startswith("patient_info") else "case_facts": [dict(
            field=field, key=key, value=new, status="PRESENT", source=source, change_type=action)]},
        conflict_answers=[dict(conflict_id=cid, action=action, source=source)])
    merged = update_clinical_state(pending.state, message, raw, facts=pending.facts,
                                  conflicts=pending.conflicts, asked_conflicts=[cid])
    assert not merged.conflicts and merged.facts[0] == accepted.facts[0]
    assert merged.facts[-1].value == new and merged.facts[-1].source.message_id == message.message_id
    if field.endswith("vitals"):
        event = merged.state.cases[0].progress_history[-1]
        assert (event.old_value, event.new_value, event.type) == (38, 39, "TEMPORAL_CHANGE")


def test_duplicate_requirements_deduplicate_or_reject_conflicting_policy():
    result = evaluate_requirements(intake_state(True), additional=[extra(), extra()])
    assert len(result.selected) == 1
    with pytest.raises(ValueError, match="conflicting"):
        evaluate_requirements(intake_state(True), additional=[extra(), extra(priority="CRITICAL")])
    with pytest.raises(ValueError, match="another case"):
        evaluate_requirements(intake_state(True), additional=[extra(target_case_id="other")])


def test_doctors_need_no_case_allowlist():
    conversation, _, _ = doctor_review()
    draft = prepare_doctor_handoff(conversation, "c1", DoctorContext(doctor_id="another_doctor"))
    assert draft.doctor_id == "another_doctor"


def test_resolved_case_does_not_restart_questions_without_new_intake():
    state = intake_state()
    state.cases[0].status = "RESOLVED"
    result = evaluate_requirements(state)
    assert result.status == "NO_REPLY"
    assert result.question is None


from medical_chatbot.agents.intake.question_generator import generate_question, QuestionGenerationError
import json


def fake_question(payload):
    return json.dumps({"question": "Câu hỏi do model giả lập tạo ra?",
                       "scope_ids": [s["id"] for s in payload["approved_scopes"]]})


def test_llm_receives_selected_scopes_and_context_without_mutation():
    result = evaluate_requirements(intake_state())
    snapshot = result.model_dump()
    def respond(payload):
        assert payload["case"]["chief_complaint"] == "headache"
        assert [s["requirement"]["key"] for s in payload["approved_scopes"]] == ["onset", "duration"]
        return fake_question(payload)
    assert generate_question(result, generate_json=respond)
    assert result.model_dump() == snapshot
    assert all(r.asked_count == 0 for r in result.selected)


@pytest.mark.parametrize("response", [
    "not json", "{}", '{"question":" ","scope_ids":["r0","r1"]}',
    '{"question":"test?","scope_ids":["unexpected"]}',
    '{"question":"test?","scope_ids":["r0"]}',
    '{"question":"test?","scope_ids":["r0","r1","r1"]}',
])
def test_bad_llm_response_does_not_mark_requirements_asked(response):
    result = evaluate_requirements(intake_state())
    with pytest.raises(QuestionGenerationError):
        generate_question(result, generate_json=lambda _: response)
    assert all(r.asked_count == 0 for r in result.selected)
    assert evaluate_requirements(result.state).status == "ASK_MORE"


def test_llm_timeout_has_no_template_fallback_or_secret_leak():
    def timeout(_):
        raise TimeoutError("secret request contents")
    with pytest.raises(QuestionGenerationError) as caught:
        generate_question(evaluate_requirements(intake_state()), generate_json=timeout)
    assert "secret" not in str(caught.value)


def test_delivery_tracking_is_separate_from_generation():
    result = evaluate_requirements(intake_state())
    question = generate_question(result, generate_json=fake_question)
    sent = mark_question_sent(result, question)
    assert all(r.asked_count == 1 for r in sent.selected)
    assert all(r.asked_count == 0 for r in result.selected)
    with pytest.raises(ValueError):
        mark_question_sent(sent, question)


def test_no_llm_for_doctor_mode_or_waiting_risk():
    def fail(_):
        pytest.fail("Unexpected LLM call")
    state = intake_state()
    state.cases[0].response_mode = "DOCTOR_ACTIVE"
    assert generate_question(evaluate_requirements(state), generate_json=fail) is None
    assert generate_question(evaluate_requirements(intake_state(True)), generate_json=fail) is None


def test_clarification_uses_llm_instead_of_fixed_question():
    result = evaluate_requirements(ClinicalState())
    assert result.question is None
    assert generate_question(result, generate_json=fake_question)


def test_gemini_sdk_request_configuration_and_client_cleanup(monkeypatch):
    import sys
    from types import ModuleType, SimpleNamespace
    from medical_chatbot.agents.intake.question_generator import gemini_generate
    captured = {}
    class Client:
        def __init__(self, **kwargs):
            captured["client"] = kwargs
            self.models = SimpleNamespace(generate_content=self.request)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            captured["closed"] = True
        def request(self, **kwargs):
            captured["request"] = kwargs
            return SimpleNamespace(text='{"question":"test?","scope_ids":["r0"]}')
    google = ModuleType("google")
    google.genai = SimpleNamespace(Client=Client)
    dotenv = ModuleType("dotenv")
    dotenv.load_dotenv = lambda **kwargs: None
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "dotenv", dotenv)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    monkeypatch.setenv("GEMINI_TIMEOUT_MS", "10000")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    assert gemini_generate({"approved_scopes": []})
    assert captured["client"]["http_options"] == {"timeout": 10000, "retry_options": {
        "attempts": 5, "initial_delay": 2.0, "max_delay": 30.0,
        "http_status_codes": [429, 500, 502, 503, 504]}}
    assert captured["request"]["model"] == "test-model"
    assert captured["request"]["config"]["response_mime_type"] == "application/json"
    assert captured["closed"]


from medical_chatbot.agents.intake.input_processor import process_input, InputProcessingError, ExtractionOutput
from medical_chatbot.requirements.engine import make_question_message


@pytest.mark.parametrize("status,retryable", [(400, False), (401, False), (429, True), (503, True)])
def test_gemini_request_errors_only_retry_transient_statuses(monkeypatch, status, retryable):
    import sys
    from types import ModuleType, SimpleNamespace
    from medical_chatbot.agents.intake.question_generator import gemini_generate
    class ProviderError(Exception):
        code = status
    class Client:
        def __init__(self, **_kwargs):
            self.models = SimpleNamespace(generate_content=self.request)
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            pass
        def request(self, **_kwargs):
            raise ProviderError("secret provider payload")
    google, dotenv = ModuleType("google"), ModuleType("dotenv")
    google.genai = SimpleNamespace(Client=Client)
    dotenv.load_dotenv = lambda **_kwargs: None
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "dotenv", dotenv)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MIN_INTERVAL_MS", "0")
    with pytest.raises(QuestionGenerationError) as caught:
        gemini_generate({})
    assert caught.value.processing_error.retryable is retryable
    assert "secret" not in str(caught.value)


def extraction_context():
    result = evaluate_requirements(intake_state())
    question = make_question_message(result, "Khi nào bắt đầu, kéo dài bao lâu?", message_id="q1",
                                     timestamp=datetime.fromisoformat("2026-11-02T10:00:00+07:00"))
    sent = mark_question_sent(result, question.content)
    conversation = Conversation(conversation_id="conv", patient_id="p", clinical_state=sent.state,
                                messages=[question])
    message = Message(message_id="u1", role="USER", content="two days",
                      timestamp="2026-11-02T10:01:00+07:00")
    return conversation, message


def extracted_duration():
    return {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"},
            "case_facts": [{"field": "present_illness.duration", "key": "duration", "value": "two days",
                "status": "PRESENT", "source": {"message_id": "u1", "source_text": "two days"}}]}


@pytest.mark.parametrize("content,value", [
    ("Đau nhẹ, tôi vẫn làm việc bình thường.", "Đau nhẹ, tôi vẫn làm việc bình thường."),
    ("Tôi không biết chấm mấy điểm, nhưng vẫn đi làm được.", "vẫn đi làm được"),
])
def test_qualitative_severity_answers_without_inventing_a_score(content, value):
    from medical_chatbot.requirements.satisfaction import is_satisfied
    conversation, message = extraction_context()
    requirement = Requirement(key="severity", target="present_illness.severity", target_case_id="c1",
        priority="HIGH", blocking=True, source="AGENT_2", reason="Mức độ ảnh hưởng sinh hoạt?")
    conversation.messages[-1].asked_requirements = [requirement]
    conversation.clinical_state.cases[0].missing_information = [requirement]
    message.content = content
    raw = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"}, "facts": [
        dict(field="present_illness.severity", key="severity", value=value, status="PRESENT",
             source={"message_id": "u1", "source_text": value})]}
    extracted = process_input(conversation, message, generate_json=lambda _: json.dumps(raw))
    merged = update_clinical_state(conversation.clinical_state, message, extracted)
    assert not extracted.unavailable_answers and not merged.conflicts
    assert merged.state.cases[0].present_illness.severity == value
    assert is_satisfied(merged.state, requirement, merged.facts)


def test_no_thermometer_preserves_subjective_feeling_without_measured_temperature():
    conversation, message = extraction_context()
    requirement = Requirement(key="temperature", target="clinical_data.vitals", target_case_id="c1",
        priority="HIGH", blocking=True, source="AGENT_2", reason="Đã đo nhiệt độ chưa?")
    conversation.messages[-1].asked_requirements = [requirement]
    conversation.clinical_state.cases[0].missing_information = [requirement]
    message.content = "Tôi không có nhiệt kế, chỉ thấy hơi nóng."
    raw = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"}, "facts": [
        dict(field="clinical_data.other", key="subjective_warmth", value="thấy hơi nóng", status="PRESENT",
             source={"message_id": "u1", "source_text": "thấy hơi nóng"})],
        "unavailable_answers": [dict(key="nhiệt độ", target_case_id="c1", status="UNAVAILABLE",
            source={"message_id": "u1", "source_text": "không có nhiệt kế"})]}
    extracted = process_input(conversation, message, generate_json=lambda _: json.dumps(raw))
    merged = update_clinical_state(conversation.clinical_state, message, extracted)
    case = merged.state.cases[0]
    assert not merged.conflicts and case.clinical_data.vitals == {}
    assert "thấy hơi nóng" in case.clinical_data.other
    assert next(r for r in case.missing_information if r.key == "temperature").status == "UNAVAILABLE"
    assert not any(f.field.value == "clinical_data.vitals" for f in merged.facts)


@pytest.mark.parametrize("provider_field, key, value", [
    ("present_illness.associated_symptoms", "sốt", "nhiệt độ đo 37,8 độ C"),
    ("clinical_data.vitals", "nhiệt độ", 37.8),
])
def test_measured_temperature_keeps_its_unit_and_source(provider_field, key, value):
    conversation, message = extraction_context()
    source_text = "nhiệt độ đo 37,8 độ C"
    message.content = f"Tôi thấy hơi nóng, {source_text}."
    raw = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"}, "facts": [
        dict(field=provider_field, key=key, value=value, status="PRESENT",
             source={"message_id": "u1", "source_text": source_text}),
        dict(field="present_illness.associated_symptoms", key="thấy nóng", value="thấy hơi nóng",
             status="PRESENT", source={"message_id": "u1", "source_text": "thấy hơi nóng"}),
    ]}
    extracted = process_input(conversation, message, generate_json=lambda _: json.dumps(raw))
    merged = update_clinical_state(conversation.clinical_state, message, extracted)
    case = merged.state.cases[0]
    assert case.clinical_data.vitals == {"temperature": "37,8 độ C"}
    assert case.present_illness.associated_symptoms == ["thấy hơi nóng"]
    assert len(merged.facts) == 2 and merged.facts[0].source.source_text == source_text


def test_new_temperature_does_not_silently_overwrite_a_saved_alias():
    state = intake_state()
    state.cases[0].clinical_data.vitals = {"nhiet_do": "37,8 độ C", "pulse": 80}
    conflict = run(state, field="clinical_data.vitals", key="nhiệt độ", value="38,5 độ C",
                   text="Nhiệt độ 38,5 độ C.")
    assert len(conflict.conflicts) == 1 and conflict.conflicts[0].old_value == "37,8 độ C"
    updated = run(state, field="clinical_data.vitals", key="nhiệt độ", value="38,5 độ C",
                  text="Bây giờ nhiệt độ 38,5 độ C.", change="TEMPORAL_CHANGE")
    assert updated.state.cases[0].clinical_data.vitals == {"temperature": "38,5 độ C", "pulse": 80}
    assert updated.state.cases[0].progress_history[-1].old_value == "37,8 độ C"


def test_extract_short_answer_uses_question_context_and_merges_partial_answer():
    conversation, message = extraction_context()
    before = conversation.model_dump()
    def respond(payload):
        assert payload["last_question"]["message_id"] == "q1"
        assert [r["key"] for r in payload["last_question"]["asked_requirements"]] == ["onset", "duration"]
        return json.dumps(extracted_duration())
    extracted = process_input(conversation, message, generate_json=respond)
    merged = update_clinical_state(conversation.clinical_state, message, extracted)
    assert merged.state.cases[0].present_illness.duration == "two days"
    assert merged.state.cases[0].present_illness.onset is None
    assert conversation.model_dump() == before


@pytest.mark.parametrize("error", ["wrong_case", "wrong_source_id", "fake_excerpt", "control_field", "bad_json"])
def test_bad_extraction_is_rejected_without_mutation(error):
    conversation, message = extraction_context()
    data = extracted_duration()
    if error == "wrong_case":
        data["case_result"]["target_case_id"] = "foreign"
    elif error == "wrong_source_id":
        data["case_facts"][0]["source"]["message_id"] = "q1"
    elif error == "fake_excerpt":
        data["case_facts"][0]["source"]["source_text"] = "invented"
    elif error == "control_field":
        data["case_facts"][0]["field"] = "response_mode"
    raw = "not json" if error == "bad_json" else json.dumps(data)
    with pytest.raises(InputProcessingError):
        process_input(conversation, message, generate_json=lambda _: raw)
    assert conversation.clinical_state.cases[0].present_illness.duration is None


def test_explicit_unknown_answer_is_recorded_without_referral():
    conversation, message = extraction_context()
    message.content = "I do not remember"
    raw = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"},
           "unavailable_answers": [{"key": "onset", "target_case_id": "c1", "status": "UNKNOWN",
               "source": {"message_id": "u1", "source_text": "do not remember"}}]}
    extracted = process_input(conversation, message, generate_json=lambda _: json.dumps(raw))
    merged = update_clinical_state(conversation.clinical_state, message, extracted)
    assert evaluate_requirements(merged.state).status == "ASK_MORE"


def test_unknown_answer_preserves_other_patient_facts_without_case_id_access():
    conversation, message = extraction_context()
    requirement = Requirement(key="course", target="present_illness.course", target_case_id="c1",
        source="CORE", priority="HIGH", reason="Course question", blocking=True, asked_count=1)
    conversation.messages[-1].asked_requirements = [requirement]
    conversation.clinical_state.cases[0].missing_information = [requirement]
    message.content = "Tôi 30 tuổi, nhưng không rõ diễn biến."
    data = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"}, "facts": [
        {"field": "patient_info.age", "key": "age", "value": 30, "status": "PRESENT",
         "source": {"message_id": "u1", "source_text": "Tôi 30 tuổi"}},
        {"field": "present_illness.course", "key": "course", "value": None, "status": "UNCERTAIN",
         "source": {"message_id": "u1", "source_text": "không rõ diễn biến"}},
    ]}
    extracted = process_input(conversation, message, generate_json=lambda _: json.dumps(data))
    assert [f.value for f in extracted.patient_facts] == [30]
    assert not extracted.case_facts
    assert extracted.unavailable_answers[0].key == "course"
    merged = update_clinical_state(conversation.clinical_state, message, extracted)
    assert merged.state.patient_info.age == 30
    assert merged.state.cases[0].missing_information[0].status == "UNKNOWN"


def test_known_factor_is_kept_when_user_does_not_know_additional_factors():
    conversation, message = extraction_context()
    requirement = Requirement(key="relieving_factors", target="present_illness.relieving_factors",
        target_case_id="c1", source="CORE", priority="HIGH", reason="Relief question", blocking=True)
    conversation.messages[-1].asked_requirements = [requirement]
    conversation.clinical_state.cases[0].missing_information = [requirement]
    message.content = "Nghỉ ngơi giúp giảm đau; tôi không biết thêm yếu tố nào khác."
    data = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"}, "facts": [
        {"field": "present_illness.relieving_factors", "key": "rest", "value": "nghỉ ngơi",
         "status": "PRESENT", "source": {"message_id": "u1", "source_text": "Nghỉ ngơi giúp giảm đau"}},
    ]}
    extracted = process_input(conversation, message, generate_json=lambda _: json.dumps(data))
    assert not extracted.unavailable_answers
    merged = update_clinical_state(conversation.clinical_state, message, extracted)
    result = evaluate_requirements(merged.state, facts=merged.facts)
    assert "relieving_factors" not in {r.key for r in result.state.cases[0].missing_information}


def test_unasked_refusal_cannot_mark_another_requirement_unavailable():
    conversation, message = extraction_context()
    raw = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"},
           "unavailable_answers": [{"key": "course", "target_case_id": "c1", "status": "DECLINED",
               "source": {"message_id": "u1", "source_text": "two days"}}]}
    with pytest.raises(InputProcessingError):
        process_input(conversation, message, generate_json=lambda _: json.dumps(raw))


@pytest.mark.parametrize("persistent", [False, True])
def test_multiple_scalar_modifiers_are_repaired_not_merged_as_a_conflict(monkeypatch, persistent):
    from medical_chatbot.agents.intake import input_processor
    conversation, message = extraction_context()
    message.content = "Đau vùng trên rốn, không lan. Tôi 30 tuổi."
    source = dict(message_id=message.message_id, source_text="Đau vùng trên rốn, không lan.")
    location = dict(field="present_illness.location", key="location", value="vùng trên rốn",
                    status="PRESENT", source=source)
    raw = dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[
        location, dict(location, value="không lan"),
        dict(field="patient_info.age", key="age", value=30, status="PRESENT",
             source=dict(message_id=message.message_id, source_text="Tôi 30 tuổi"))])
    calls = []
    def provider(payload, **kwargs):
        calls.append(payload)
        if len(calls) == 1 or persistent:
            return json.dumps(raw)
        assert payload["validation_errors"][0]["type"] == "multiple_scalar_values"
        return json.dumps(raw | {"facts": [dict(location, value="vùng trên rốn, không lan"), raw["facts"][-1]]})
    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    original = conversation.model_dump()
    if persistent:
        with pytest.raises(InputProcessingError, match="multiple_scalar_values"):
            process_input(conversation, message)
    else:
        extracted = process_input(conversation, message)
        merged = update_clinical_state(conversation.clinical_state, message, extracted)
        assert not merged.conflicts
        assert merged.state.cases[0].present_illness.location == "vùng trên rốn, không lan"
        assert merged.state.patient_info.age == 30
    assert len(calls) == 2 and conversation.model_dump() == original


@pytest.mark.parametrize("persistent", [False, True])
def test_unknown_conflict_clarification_keeps_other_facts_and_unresolved_values(monkeypatch, persistent):
    from medical_chatbot.agents.intake import input_processor
    first = run(value="two days")
    conflict = run(first.state, value="three days", text="three days", facts=first.facts)
    assert len(conflict.conflicts) == 1
    conversation, message = extraction_context()
    conversation.clinical_state = conflict.state
    conversation.messages[-1].asked_requirements = []
    message.content = "Tôi không rõ. Tôi 30 tuổi."
    raw = dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[
        dict(field="patient_info.age", key="age", value=30, status="PRESENT",
             source=dict(message_id=message.message_id, source_text="Tôi 30 tuổi"))],
        unavailable_answers=[dict(key="duration", target_case_id="c1", status="UNKNOWN",
            source=dict(message_id=message.message_id, source_text="Tôi không rõ"))])
    calls = []
    def provider(payload, **kwargs):
        calls.append(payload)
        assert payload["unresolved_conflicts"]
        if len(calls) == 1 or persistent:
            return json.dumps(raw)
        assert payload["validation_errors"][0]["type"] == "unasked_unavailable_answer"
        return json.dumps(raw | {"unavailable_answers": []})
    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    extracted = process_input(conversation, message, conflicts=conflict.conflicts)
    merged = update_clinical_state(conversation.clinical_state, message, extracted,
                                  facts=conflict.facts, conflicts=conflict.conflicts)
    assert len(calls) == 2 and not extracted.unavailable_answers
    assert merged.state.patient_info.age == 30
    assert merged.state.cases[0].present_illness.duration == "two days"
    assert merged.conflicts == conflict.conflicts


def test_new_case_extraction_and_ambiguous_case_keep_routing_in_code():
    conversation = Conversation(conversation_id="conv", patient_id="p")
    message = Message(message_id="u1", role="USER", content="headache",
                      timestamp="2026-11-02T10:01:00+07:00")
    raw = {"case_result": {"resolution": "NEW_CASE", "new_problem": "headache"},
           "case_facts": [{"field": "chief_complaint", "key": "chief_complaint", "value": "headache",
               "status": "PRESENT", "source": {"message_id": "u1", "source_text": "headache"}}]}
    extracted = process_input(conversation, message, generate_json=lambda _: json.dumps(raw))
    assert update_clinical_state(conversation.clinical_state, message, extracted).state.cases
    raw["case_result"] = {"resolution": "UNCERTAIN"}
    extracted = process_input(conversation, message, generate_json=lambda _: json.dumps(raw))
    result = update_clinical_state(conversation.clinical_state, message, extracted)
    assert not result.state.cases and len(result.pending) == 1


def test_extraction_provider_failure_does_not_leak_raw_text():
    conversation, message = extraction_context()
    def fail(_):
        raise RuntimeError("secret patient text")
    with pytest.raises(InputProcessingError) as caught:
        process_input(conversation, message, generate_json=fail)
    assert "secret" not in str(caught.value)


def test_question_metadata_is_only_allowed_on_ai_messages():
    conversation, message = extraction_context()
    with pytest.raises(ValidationError):
        Message.model_validate(message.model_dump() | {"asked_requirements": conversation.messages[0].asked_requirements})


def test_extraction_schema_has_no_recursive_json_value_reference():
    schema = ExtractionOutput.model_json_schema()
    assert "JsonValue" not in schema.get("$defs", {})
    assert "facts" in schema["properties"]
    assert "patient_facts" not in schema["properties"]
    assert "case_facts" not in schema["properties"]
    assert "value" in schema["$defs"]["ExtractedFact"]["required"]


def test_negated_scalar_modifier_is_repaired_before_state_merge(monkeypatch):
    from medical_chatbot.agents.intake import input_processor
    conversation, message = extraction_context()
    message.content = "dull pain, not pulsating"
    present = dict(field="present_illness.character", key="character", value="dull pain",
        status="PRESENT", source={"message_id": "u1", "source_text": "dull pain"})
    absent = dict(present, status="ABSENT", value=None,
        source={"message_id": "u1", "source_text": "not pulsating"})
    data = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"},
            "facts": [present, absent]}
    calls = []
    def provider(payload, **_kwargs):
        calls.append(payload)
        if len(calls) == 1:
            return json.dumps(data)
        assert "scalar" in payload["validation_errors"][0]["msg"]
        assert payload["previous_response"]
        combined = dict(present, value=message.content,
                        source={"message_id": "u1", "source_text": message.content})
        return json.dumps(data | {"facts": [combined]})
    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    result = process_input(conversation, message)
    merged = update_clinical_state(conversation.clinical_state, message, result)
    assert len(calls) == 2
    assert not merged.conflicts
    assert merged.state.cases[0].present_illness.character == message.content


def test_explicit_temporal_scalar_presence_change_is_not_discarded():
    data = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"}, "facts": [
        dict(field="present_illness.character", key="character", value="dull pain", status="PRESENT",
             source={"message_id": "u1", "source_text": "previously dull pain"}),
        dict(field="present_illness.character", key="character", value=None, status="ABSENT",
             change_type="TEMPORAL_CHANGE", source={"message_id": "u1", "source_text": "now no pain"}),
    ]}
    assert len(ExtractionOutput.model_validate(data).facts) == 2


@pytest.mark.parametrize("conflicting_field", ["course", "location"])
def test_scalar_modifier_repair_keeps_other_facts_and_does_not_mutate_input(monkeypatch, conflicting_field):
    from medical_chatbot.agents.intake import input_processor
    conversation, message = extraction_context()
    message.content = "Mức độ đau không thay đổi. Đau hai bên vùng trán, không lan ra nơi khác."
    original = conversation.model_dump()
    course = dict(field="present_illness.course", key="course", value="không thay đổi", status="PRESENT",
                  source={"message_id": "u1", "source_text": "không thay đổi"})
    location = dict(field="present_illness.location", key="location", value="hai bên vùng trán, không lan ra nơi khác", status="PRESENT",
                    source={"message_id": "u1", "source_text": "hai bên vùng trán, không lan ra nơi khác"})
    conflict = course if conflicting_field == "course" else location
    invalid = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"},
               "facts": [course, dict(conflict, status="ABSENT", value=None), location]}
    calls = []
    def provider(payload, **kwargs):
        calls.append(payload)
        if len(calls) == 1:
            return json.dumps(invalid)
        assert payload["validation_errors"][0]["type"] == "scalar_status_conflict"
        assert f"present_illness.{conflicting_field}" in payload["validation_errors"][0]["msg"]
        return json.dumps(invalid | {"facts": [course, location]})
    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    result = process_input(conversation, message)
    assert len(calls) == 2 and conversation.model_dump() == original
    merged = update_clinical_state(conversation.clinical_state, message, result)
    assert not merged.conflicts and len(merged.facts) == 2
    assert merged.state.cases[0].present_illness.course == "không thay đổi"
    assert merged.state.cases[0].present_illness.location == location["value"]


@pytest.mark.parametrize("persistent", [False, True])
def test_internal_extraction_rule_is_repaired_before_returning(monkeypatch, persistent):
    from medical_chatbot.agents.intake import input_processor
    conversation, message = extraction_context()
    original = conversation.model_dump()
    data = extracted_duration()
    data["facts"] = data.pop("case_facts")
    calls = []
    def provider(payload, **kwargs):
        calls.append(payload)
        if len(calls) == 2:
            assert payload["validation_errors"][0]["type"] == "rag_reason_mismatch"
        return json.dumps(data | {"rag_reason": "unused reason" if persistent or len(calls) == 1 else None})
    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    if persistent:
        with pytest.raises(InputProcessingError, match="rag_reason_mismatch"):
            process_input(conversation, message)
    else:
        result = process_input(conversation, message)
        assert [f.value for f in result.case_facts] == ["two days"]
        assert not result.need_medical_rag and result.rag_reason is None
    assert len(calls) == 2 and conversation.model_dump() == original


def test_scalar_validation_rule_is_logged_without_patient_values(caplog):
    conversation, message = extraction_context()
    message.content = "PRIVATE_PATIENT_TEXT"
    fact = dict(field="present_illness.course", key="course", value=message.content, status="PRESENT",
                source={"message_id": "u1", "source_text": message.content})
    raw = {"case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"},
           "facts": [fact, dict(fact, status="ABSENT", value=None)]}
    with pytest.raises(InputProcessingError, match="scalar_status_conflict") as caught:
        process_input(conversation, message, generate_json=lambda _: json.dumps(raw))
    assert "scalar_status_conflict" in caplog.text
    assert "present_illness.course: scalar_status_conflict" in str(caught.value)
    assert message.content not in caplog.text + str(caught.value)


def test_invalid_present_fact_is_omitted_after_one_corrective_extraction(monkeypatch):
    from medical_chatbot.agents.intake import input_processor
    conversation, message = extraction_context()
    data = extracted_duration()
    invalid = dict(field="present_illness.onset", key="onset", value=None, status="PRESENT",
                   source={"message_id": "u1", "source_text": "two days"})
    data["facts"] = [invalid, data.pop("case_facts")[0]]
    calls = []

    def provider(payload, *, system_instruction, response_schema):
        calls.append(system_instruction)
        return json.dumps(data)

    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    result = process_input(conversation, message)

    assert len(calls) == 2
    assert [fact.field.value for fact in result.case_facts] == ["present_illness.duration"]
    assert result.case_facts[0].value == "two days"
    merged = update_clinical_state(conversation.clinical_state, message, result)
    assert merged.state.cases[0].present_illness.onset is None
    assert evaluate_requirements(merged.state, facts=merged.facts).status == "ASK_MORE"


def test_real_provider_scope_failure_is_classified_by_code(monkeypatch):
    from medical_chatbot.agents.intake import input_processor
    conversation = Conversation(conversation_id="conv", patient_id="synthetic")
    message = Message(message_id="msg_001", role="USER", content="Tôi 30 tuổi, thỉnh thoảng bị chóng mặt.",
                      timestamp="2026-11-13T10:00:00+07:00")
    # Reproduces the structure observed from Gemini: all facts in patient_facts.
    facts = [dict(field=field, key=key, value=value, status="PRESENT",
                  source=dict(message_id="msg_001", source_text=text)) for field, key, value, text in [
        ("patient_info.age", "age", 30, "Tôi 30 tuổi"),
        ("chief_complaint", "chief_complaint", "chóng mặt", "chóng mặt"),
        ("present_illness.frequency", "frequency", "thỉnh thoảng", "thỉnh thoảng")]]
    raw = dict(case_result=dict(resolution="NEW_CASE", target_case_id=None, new_problem="chóng mặt"),
               patient_facts=facts, case_facts=[], need_medical_rag=False, rag_reason=None)
    legacy = process_input(conversation, message, generate_json=lambda _: json.dumps(raw))
    assert [p.field.value for p in legacy.patient_facts] == ["patient_info.age"]
    assert len(legacy.case_facts) == 2

    def provider(payload, *, system_instruction, response_schema):
        assert "facts" in response_schema["properties"]
        assert "patient_facts" not in response_schema["properties"]
        return json.dumps({"case_result": raw["case_result"], "facts": facts})
    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    extracted = process_input(conversation, message)
    merged = update_clinical_state(conversation.clinical_state, message, extracted)
    assert merged.state.patient_info.age == 30
    assert merged.state.cases[0].chief_complaint == "chóng mặt"
    assert merged.state.cases[0].present_illness.frequency == "thỉnh thoảng"
    assert not merged.rejected


def test_flat_extraction_still_rejects_invalid_sources_and_rag_flags():
    conversation, message = extraction_context()
    data = extracted_duration()
    data["facts"] = data.pop("case_facts")
    data["facts"][0]["source"]["source_text"] = "invented"
    with pytest.raises(InputProcessingError) as caught:
        process_input(conversation, message, generate_json=lambda _: json.dumps(data))
    assert "fact_source_not_current_message_or_exact_excerpt" in str(caught.value)
    data["facts"][0]["source"]["source_text"] = message.content
    data["rag_reason"] = "reason without flag"
    with pytest.raises(InputProcessingError) as caught:
        process_input(conversation, message, generate_json=lambda _: json.dumps(data))
    assert "response: rag_reason_mismatch" in str(caught.value)


def test_bad_source_in_one_fact_keeps_other_verified_facts(monkeypatch):
    import medical_chatbot.agents.intake.input_processor as input_processor

    conversation, message = extraction_context()
    message.content = "two days and fever"
    data = {
        "case_result": {"resolution": "OLD_CASE", "target_case_id": "c1"},
        "facts": [
            {"field": "present_illness.duration", "key": "duration", "value": "two days",
             "status": "PRESENT", "source": {"message_id": "u1", "source_text": "two days"}},
            {"field": "present_illness.associated_symptoms", "key": "fever", "value": "fever",
             "status": "PRESENT", "source": {"message_id": "u1", "source_text": "invented"}},
        ],
    }
    calls = []
    monkeypatch.setattr(input_processor, "gemini_generate",
                        lambda *args, **kwargs: calls.append(kwargs) or json.dumps(data))

    result = input_processor.process_input(conversation, message)

    assert len(calls) == 2
    assert [fact.value for fact in result.case_facts] == ["two days"]
    assert result.source_rejected_count == 1


def test_mixed_wire_formats_are_rejected():
    conversation, message = extraction_context()
    data = extracted_duration() | {"facts": []}
    with pytest.raises(InputProcessingError):
        process_input(conversation, message, generate_json=lambda _: json.dumps(data))


def test_duplicated_onset_cannot_silently_satisfy_total_duration():
    conversation, message = extraction_context()
    message.content = "Tôi bắt đầu bị khoảng một tuần trước."
    def raw(field, value, quote):
        return dict(field=f"present_illness.{field}", key=field, value=value, status="PRESENT",
                    source=dict(message_id=message.message_id, source_text=quote))
    data = dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[
        raw("onset", "một tuần trước", message.content),
        raw("duration", "một tuần trước", message.content)])
    result = process_input(conversation, message, generate_json=lambda _: json.dumps(data))
    assert [p.field.value for p in result.case_facts] == ["present_illness.onset"]
    # Independently stated total duration must still be accepted.
    message.content += " Tổng thời gian là một tuần."
    data["facts"][1] = raw("duration", "một tuần", "Tổng thời gian là một tuần.")
    result = process_input(conversation, message, generate_json=lambda _: json.dumps(data))
    assert len(result.case_facts) == 2


def test_temperature_change_keeps_current_value_and_keyed_history():
    first = run(field="clinical_data.vitals", key="temperature", value=38)
    second = run(first.state, field="clinical_data.vitals", key="temperature", value=39,
                 text="now temperature is 39", change="TEMPORAL_CHANGE", facts=first.facts)
    case = second.state.cases[0]
    assert case.clinical_data.vitals["temperature"] == 39
    event = case.progress_history[-1]
    assert (event.key, event.old_value, event.new_value, event.type) == ("temperature", 38, 39, "TEMPORAL_CHANGE")
    assert first.state.cases[0].clinical_data.vitals["temperature"] == 38


def test_unknown_word_does_not_count_as_now_temporal_evidence():
    first = run(field="clinical_data.vitals", key="temperature", value=38)
    second = run(first.state, field="clinical_data.vitals", key="temperature", value=39,
                 text="unknown temperature 39", change="TEMPORAL_CHANGE", facts=first.facts)
    assert second.conflicts
    assert second.state.cases[0].clinical_data.vitals["temperature"] == 38


@pytest.mark.parametrize("text,accepted", [
    ("Tôi đính chính vị trí là hai cẳng tay.", True),
    ("Xin đính chính vị trí là hai cẳng tay.", True),
    ("Tôi không đính chính vị trí.", False),
    ("Tôi chỉ hỏi về việc đính chính vị trí.", False),
])
def test_explicit_vietnamese_correction_resolves_pending_location(text, accepted):
    first = run(field="present_illness.location", key="location", value="da tay")
    pending = run(first.state, field="present_illness.location", key="location", value="hai cẳng tay",
                  facts=first.facts)
    assert pending.conflicts
    result = run(pending.state, text=text, field="present_illness.location", key="location",
                 value="hai cẳng tay", change="CORRECTION", facts=pending.facts, conflicts=pending.conflicts)
    assert result.state.cases[0].present_illness.location == ("hai cẳng tay" if accepted else "da tay")
    assert bool(result.conflicts) is not accepted
    assert first.state.cases[0].present_illness.location == "da tay"


def test_older_message_cannot_replace_latest_value_with_temporal_cue():
    first = run(field="clinical_data.vitals", key="temperature", value=39)
    latest = first.facts[0].model_copy(update={"observed_at": datetime.fromisoformat("2026-10-30T11:00:00+07:00")})
    older = run(first.state, field="clinical_data.vitals", key="temperature", value=38,
                text="now temperature 38", change="TEMPORAL_CHANGE", facts=[latest])
    assert older.state.cases[0].clinical_data.vitals["temperature"] == 39
    assert older.conflicts


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_clinical_values_are_rejected(value):
    with pytest.raises(ValidationError):
        run(field="clinical_data.vitals", key="temperature", value=value)
