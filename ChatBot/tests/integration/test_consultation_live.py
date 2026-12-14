"""Opt-in: real Gemini, saved Atlas evidence, and optional Tavily fallback.

MEDCARE_TEST_CONSULTATION_LIVE=1 python -m pytest tests/integration/test_consultation_live.py -s
Only synthetic patient data is sent; Atlas is read-only. No conversation is stored.
"""
import json
import os

import pytest

from medical_chatbot.agents.consultation.graph import run_consultation
from medical_chatbot.agents.consultation.evaluator import _audit_conclusion
from medical_chatbot.rag import Citation, IntakeRag, RagResult, RetrievedChunk
from medical_chatbot.schemas.clinical_state import ClinicalCase, ClinicalState
from medical_chatbot.schemas.consultation import ConsultationAnswer, ConsultationInput
from medical_chatbot.schemas.conversation import Conversation, Message
from medical_chatbot.schemas.facts import Fact
from medical_chatbot.schemas.risk import RiskResult

pytestmark = pytest.mark.skipif(os.getenv("MEDCARE_TEST_CONSULTATION_LIVE") != "1",
                               reason="Real consultation providers are opt-in")

CHUNK_IDS = ["ee9e6667ce55d3914e815820", "c6cf299becddb55702970b88",
             "57753411000db9dd479ebc73", "8de0d0440341a28a19b89fae",
             "d6b6a49523e5c6c3d832b85f"]


@pytest.fixture(scope="module")
def saved_rag():
    from dotenv import load_dotenv
    from pymongo import MongoClient
    load_dotenv()
    os.environ["GEMINI_MIN_INTERVAL_MS"] = "5000"
    with MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=10000) as client:
        collection = client[os.getenv("MONGODB_DATABASE", "medcare_chatbot")]["rag_chunks"]
        records = {item["chunk_id"]: item for item in collection.find(
            {"chunk_id": {"$in": CHUNK_IDS}}, {"_id": 0})}
    assert set(records) == set(CHUNK_IDS), "Saved chunks are missing; refresh test IDs explicitly"
    chunks = [RetrievedChunk.model_validate({
        key: records[cid].get(key, [] if key in {"pages", "heading_path"} else None)
        for key in ("chunk_id", "text", "source", "pages", "heading_path")
    }) for cid in CHUNK_IDS]
    return RagResult(status="READY", retrieval_source="ATLAS", sources=chunks,
                     evidence=[Citation(chunk_id=cid) for cid in CHUNK_IDS])


def patient_context(complete):
    content = ("Tôi 30 tuổi, đau đầu vùng trán âm ỉ, nhẹ khoảng một ngày, "
               "diễn tiến ổn định và không có triệu chứng kèm theo.")
    illness = dict(onset="hôm qua", duration="khoảng một ngày", course="không thay đổi",
                   location="trán", character="âm ỉ", severity="nhẹ")
    case = ClinicalCase(case_id="synthetic_headache", chief_complaint="đau đầu", present_illness=illness)
    state = ClinicalState(patient_info={"age": 30}, current_case_id=case.case_id, cases=[case])
    if complete:
        content += (
            " Cơn đau tăng dần khoảng 20 phút, không xuất hiện dữ dội đột ngột. "
            "Đau kiểu siết nhẹ ở hai bên trán, 3/10, không tăng khi đi lại, ho hay cúi người. "
            "Tôi từng đau tương tự một đến hai lần mỗi tháng trong một năm qua, mỗi đợt khoảng 4-6 giờ. "
            "Lần này sau một ngày làm việc căng thẳng và ngủ ít; nghỉ và ngủ giúp giảm đau. "
            "Không sốt, cứng cổ, yếu liệt, tê, nhìn mờ, nhìn đôi, lú lẫn hay co giật. "
            "Không buồn nôn, nôn, sợ ánh sáng hoặc tiếng động, không nghẹt hay chảy mũi. "
            "Không chấn thương đầu, không bệnh nền, không dùng thuốc và chưa uống thuốc giảm đau."
        )
        case.present_illness.character = "siết nhẹ, âm ỉ hai bên trán"
        case.present_illness.frequency = "một đến hai lần mỗi tháng trong một năm"
        case.present_illness.episode_duration = "các đợt trước khoảng 4-6 giờ"
        case.present_illness.aggravating_factors = ["căng thẳng và thiếu ngủ"]
        case.present_illness.relieving_factors = ["nghỉ và ngủ"]
        case.clinical_data.other = ["tăng dần trong 20 phút", "từng đau tương tự trong một năm"]
    message = Message(message_id="m1", role="USER", content=content, timestamp="2026-12-09T00:00:00Z")
    facts = []
    if complete:
        for key, value in zip(("onset_pattern", "previous_similar_episodes"), case.clinical_data.other):
            facts.append(Fact(fact_id=key, field="clinical_data.other", key=key, value=value,
                status="PRESENT", target_case_id=case.case_id,
                source={"message_id": "m1", "source_text": content}))
    return ConsultationInput(
        conversation=Conversation(conversation_id="synthetic_live", patient_id="synthetic",
                                  clinical_state=state, messages=[message]),
        clinical_state=state, facts=facts,
        # Seeded routing input, not a real clinical determination of safety.
        risk=RiskResult(assessment_source="LLM_SCREENING", assessment_status="ASSESSED",
                        result="SAFE", reason="Synthetic intake screening input."))


@pytest.mark.parametrize("complete", [False, True], ids=["incomplete", "detailed"])
def test_real_consultation(saved_rag, complete, tmp_path):
    data = patient_context(complete)
    result = run_consultation(data, rag=saved_rag, rag_service=IntakeRag(allow_web_search=True))
    report = dict(input=data.model_dump(mode="json"), supplied_chunks=CHUNK_IDS,
                  output=result.model_dump(mode="json"))
    text = json.dumps(report, ensure_ascii=False, indent=2)
    (tmp_path / "consultation.json").write_text(text, encoding="utf-8")
    print(text)
    assert result.status == ("READY_FOR_REVIEW" if complete else "NEED_MORE_INFO"), result.model_dump()
    if result.status == "READY_FOR_REVIEW":
        assert result.conclusion_review.decision == "PASS"
        assert result.draft_response and result.evidence_ids


@pytest.mark.parametrize("statement,doctor_report,supported", [
    ("Không có dấu hiệu thần kinh khu trú.", False, False),
    ("Nhiệt độ bình thường.", False, False),
    ("Không dị ứng thuốc.", False, False),
    ("Bạn cho biết không yếu liệt, tê hay nói khó. Nhiệt độ chưa đo, tiền sử dị ứng thuốc chưa rõ.", False, True),
    ("Bạn mô tả đau nhẹ, vẫn làm việc được; chưa biết chấm điểm đau.", False, True),
    ("Theo ghi nhận của bác sĩ trong hội thoại, khám thần kinh không có dấu hiệu khu trú.", True, True),
], ids=["invented-exam", "unmeasured-temperature", "unknown-allergies", "reported-history",
        "qualitative-severity", "documented-exam"])
def test_real_patient_findings_review(statement, doctor_report, supported, tmp_path):
    """Isolate real model provenance review; this does not validate a full consultation."""
    os.environ["GEMINI_MIN_INTERVAL_MS"] = "5000"
    data = patient_context(False)
    data.conversation.messages[0].content += (
        " Tôi không yếu liệt, tê hay nói khó. Tôi không có nhiệt kế nên chưa đo nhiệt độ. "
        "Tôi chưa biết tiền sử dị ứng thuốc. Tôi không biết chấm điểm đau nhưng đau nhẹ, vẫn làm việc được.")
    if doctor_report:
        data.conversation.messages.append(Message(message_id="doctor1", role="DOCTOR",
            content="Tôi đã khám thần kinh trực tiếp: không có dấu hiệu thần kinh khu trú.",
            timestamp="2026-12-11T00:00:00Z"))
    draft = ConsultationAnswer(status="READY_FOR_REVIEW", summary=statement,
        confirmed_findings=[statement], risk_rationale=statement, draft_response=statement)
    # No medical documents: the question is whether patient evidence establishes
    # the finding, not whether a guideline describes the disease or its management.
    review = _audit_conclusion(data, draft, RagResult(status="READY"), None)
    (tmp_path / "patient_findings_review.json").write_text(json.dumps({
        "input": data.model_dump(mode="json"), "statement": statement,
        "review": review.model_dump(mode="json"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    check = next(item for item in review.checks if item.claim_id == "quality:patient_findings")
    assert check.supported is supported, review.model_dump()
    if not supported:
        assert review.decision == "REVISE"
