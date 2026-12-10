import json
import pytest

from fastapi.testclient import TestClient

from medical_chatbot import api
from medical_chatbot.api import create_app
from medical_chatbot.agents.intake.graph import build_intake_graph
from medical_chatbot.rag import RagResult
from medical_chatbot.schemas.consultation import ConsultationOutput
from medical_chatbot.schemas.requirements import Requirement
from medical_chatbot.schemas.safety import SafetyCheckResult
from medical_chatbot.schemas.risk import ProcessingError
from tests.unit.test_intake_flow import extraction, screening


@pytest.mark.parametrize("key,target,value", [
    ("severity", "present_illness.severity", "mild"),
    ("onset_pattern", "clinical_data.other", "gradual"),
])
def test_agent1_agent2_roundtrip_asks_rag_requirement_then_concludes(monkeypatch, key, target, value):
    def extract(payload):
        data = json.loads(extraction(payload))
        if value in payload["new_message"]["content"].lower():
            data["case_facts"].append({
                "field": target, "key": key, "value": value,
                "status": "PRESENT", "source": {
                    "message_id": payload["new_message"]["message_id"], "source_text": value
                },
            })
        return json.dumps(data)

    def question(payload):
        return json.dumps({
            "question": "Bạn đánh giá mức độ đau hiện tại như thế nào?",
            "scope_ids": [item["id"] for item in payload["approved_scopes"]],
        })

    calls = []
    requirement = Requirement(
        key=key, target=target, target_case_id="case1",
        priority="HIGH", source="AGENT_2", reason="Cần biết mức độ triệu chứng", blocking=True,
    )

    def consult(data, **_kwargs):
        calls.append(data)
        if len(calls) == 1:
            item = requirement.model_copy(update={
                "target_case_id": data.clinical_state.current_case_id,
                "evidence_ids": ["c1"],
            })
            return ConsultationOutput(
                status="NEED_MORE_INFO", summary="Cần bổ sung mức độ triệu chứng.",
                requirements=[item], draft_response="Bạn đánh giá mức độ đau hiện tại như thế nào?",
                evidence_ids=["c1"],
            )
        return ConsultationOutput(
            status="READY_FOR_REVIEW", summary="Đã đủ dữ liệu tiếp nhận.",
            problem_statement="Đau đầu cấp tính.",
            working_assessment="Mẫu triệu chứng hiện chưa cho thấy diễn tiến nặng; nguyên nhân vẫn cần đánh giá lâm sàng.",
            preliminary_assessment="Mẫu đau đầu cấp tính, ổn định và mức độ nhẹ phù hợp với tình trạng chưa có diễn tiến cảnh báo; dữ liệu hiện tại chưa đủ để xác định nguyên nhân.",
            possible_explanations=["Mẫu đau đầu nguyên phát ổn định có thể phù hợp với dữ liệu hiện có; chưa có khám trực tiếp để xác nhận."],
            risk_level="NOT_ESTABLISHED", risk_rationale="Chưa xác lập dấu hiệu nguy hiểm.",
            diagnosis_status="UNCONFIRMED", urgency="MONITOR_AND_FOLLOW_UP",
            confirmed_findings=["Đau đầu khởi phát từ hôm qua, không thay đổi, mức độ nhẹ."],
            safety_net=["Đi khám ngay nếu xuất hiện dấu hiệu nặng lên."],
            recommendations=["Theo dõi diễn tiến và đi khám nếu triệu chứng nặng lên."],
            recommendation_evidence={"Theo dõi diễn tiến và đi khám nếu triệu chứng nặng lên.": ["c1"]},
            follow_up_plan="Theo dõi diễn tiến và trao đổi thêm nếu có triệu chứng mới.",
            draft_response="Đã ghi nhận đau đầu mức độ nhẹ. Nguyên nhân chưa thể xác định chắc chắn; hãy theo dõi diễn tiến và đi khám nếu nặng lên.",
            evidence_ids=["c1"],
        )

    monkeypatch.setattr(api, "run_consultation", consult)
    monkeypatch.setattr(api, "IntakeRag", lambda **_kwargs: None)
    monkeypatch.setattr(api, "generate_question", lambda *_args, **_kwargs:
                        "Bạn đánh giá mức độ đau hiện tại như thế nào?")
    monkeypatch.setattr(api, "check_consultation", lambda *_args, **_kwargs: SafetyCheckResult(
        decision="PASS", reason="Synthetic evidence check", evidence_ids=["c1"]
    ))
    graph = build_intake_graph(extract_json=extract, risk_json=screening, question_json=question)

    with TestClient(create_app(graph, database_path=":memory:")) as client:
        conversation = client.post("/conversations", json={"patient_id": "flow-test"}).json()
        url = f"/conversations/{conversation['conversation']['conversation_id']}"
        first = client.post(url + "/messages", json={
            "message_id": "u1", "content": "I have had a headache for two days."
        }).json()
        second = client.post(url + "/messages", json={
            "message_id": "u2",
            "content": "It started yesterday and is unchanged; forehead, no other symptoms, nothing makes it worse, nothing relieves it.",
        }).json()
        ask = client.post(url + "/consultation")
        third = client.post(url + "/messages", json={
            "message_id": "u3", "content": f"The answer is {value}."
        }).json()
        final = client.post(url + "/consultation")

    assert first["output"]["next_action"] == "ASK_MORE"
    assert second["output"]["next_action"] == "PASS_TO_AGENT_2"
    assert ask.status_code == 200
    assert ask.json()["status"] == "NEED_MORE_INFO"
    assert ask.json()["requirements"][0]["key"] == key
    assert third["output"]["next_action"] == "PASS_TO_AGENT_2"
    assert final.status_code == 200
    assert final.json()["status"] == "READY_FOR_REVIEW", final.json()
    assert final.json()["draft_response"]


def test_user_consultation_provider_failure_is_not_a_doctor_request(monkeypatch):
    monkeypatch.setattr(api, "IntakeRag", lambda **_kwargs: None)
    monkeypatch.setattr(api, "run_consultation", lambda *_args, **_kwargs: ConsultationOutput(
        status="FAILED", summary="Chưa hoàn tất, hãy thử lại.",
        error=ProcessingError(stage="evidence_review", code="PROVIDER",
                              message="Provider unavailable", retryable=True)))
    with TestClient(create_app(database_path=":memory:")) as client:
        created = client.post("/conversations", json={"patient_id": "retry-test"}).json()
        url = f"/conversations/{created['conversation']['conversation_id']}"
        result = client.post(url + "/consultation").json()
        assert result["status"] == "FAILED"
        assert result["purpose"] == "USER_CONCLUSION"
        assert not result["doctor_handoff"]
        assert result["error"]["retryable"]
