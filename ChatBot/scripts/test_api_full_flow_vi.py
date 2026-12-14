"""Deterministic Vietnamese API flow: Agent 1 -> Agent 2 requirement -> conclusion."""

import json
import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient

from medical_chatbot import api
from medical_chatbot.agents.intake.graph import build_intake_graph
from medical_chatbot.agents.consultation.evaluator import evaluate_consultation
from medical_chatbot.api import create_app
from medical_chatbot.rag import Citation, RagResult, RetrievedChunk
from medical_chatbot.schemas.consultation import ConsultationOutput
from medical_chatbot.schemas.requirements import Requirement
from medical_chatbot.schemas.safety import SafetyCheckResult
from tests.unit.test_intake_flow import extraction, screening


def extract_vietnamese(payload):
    translated = deepcopy(payload)
    text = translated["new_message"]["content"]
    replacements = {
        "Tôi bị đau đầu khoảng hai ngày.": "I have had a headache for two days.",
        "Bắt đầu từ hôm qua, diễn tiến không thay đổi, đau vùng trán, không có triệu chứng kèm, không có yếu tố làm nặng hoặc giảm.": (
            "It started yesterday and is unchanged; forehead, no other symptoms, "
            "nothing makes it worse, nothing relieves it."
        ),
        "Mức độ đau nhẹ.": "The pain is mild.",
    }
    translated["new_message"]["content"] = replacements.get(text, text)
    data = json.loads(extraction(translated))
    for fact in data["case_facts"]:
        fact["source"]["source_text"] = payload["new_message"]["content"]
    if not payload["clinical_state"]["cases"]:
        data["case_result"]["new_problem"] = text
    if text == "Mức độ đau nhẹ.":
        data["case_facts"].append({
            "field": "present_illness.severity", "key": "severity", "value": "nhẹ",
            "status": "PRESENT",
            "source": {"message_id": payload["new_message"]["message_id"], "source_text": text},
        })
    return json.dumps(data, ensure_ascii=False)


def question_provider(payload):
    scopes = [item["id"] for item in payload["approved_scopes"]]
    question = (
        "Bạn đánh giá mức độ đau hiện tại như thế nào?"
        if any("severity" in item for item in scopes)
        else "Bạn cho biết thời điểm bắt đầu và diễn tiến của cơn đau như thế nào?"
    )
    return json.dumps({"question": question, "scope_ids": scopes}, ensure_ascii=False)


def main():
    consultation_calls = []

    def consultation(data, **_kwargs):
        consultation_calls.append(data)
        evidence = RagResult(
            status="READY",
            evidence=[Citation(chunk_id="c1")],
            sources=[RetrievedChunk(
                chunk_id="c1",
                text="Hướng dẫn theo dõi triệu chứng đau đầu ổn định và dấu hiệu cần khám trực tiếp.",
                source="synthetic-guideline.md",
            )],
        )
        if len(consultation_calls) == 1:
            requirement = Requirement(
                key="severity", target="present_illness.severity",
                target_case_id=data.clinical_state.current_case_id,
                priority="HIGH", source="AGENT_2", reason="Cần biết mức độ triệu chứng",
                blocking=True, evidence_ids=["c1"],
            )
            evidence.requirements = [requirement]
            return evaluate_consultation(data, rag=evidence)
        draft = ConsultationOutput(
            status="READY_FOR_REVIEW", summary="Đã đủ dữ liệu tiếp nhận.",
            problem_statement="Đau đầu cấp tính.",
            working_assessment=(
                "Đau đầu khởi phát gần đây, diễn tiến ổn định và mức độ nhẹ; "
                "nguyên nhân cụ thể chưa thể xác định chỉ từ dữ liệu trò chuyện."
            ),
            possible_explanations=[
                "Mẫu đau đầu nguyên phát ổn định có thể phù hợp với dữ liệu hiện có; "
                "chưa có khám trực tiếp để xác nhận."
            ],
            preliminary_assessment=(
                "Mẫu đau đầu cấp tính, ổn định và mức độ nhẹ chưa gợi ý diễn tiến cảnh báo; "
                "dữ liệu hiện tại chưa đủ để xác định nguyên nhân."
            ),
            risk_level="NOT_ESTABLISHED",
            risk_rationale="Chưa xác lập dấu hiệu nguy hiểm từ thông tin đã cung cấp.",
            diagnosis_status="UNCONFIRMED", urgency="MONITOR_AND_FOLLOW_UP",
            confirmed_findings=[
                "Đau đầu khoảng hai ngày, bắt đầu từ hôm qua, vùng trán, mức độ nhẹ, không thay đổi."
            ],
            uncertainties=["Chưa có thăm khám trực tiếp hoặc dữ liệu cận lâm sàng."],
            safety_net=[
                "Đi khám ngay nếu đau tăng nhanh, yếu liệt, lú lẫn, co giật, sốt cao hoặc nôn nhiều."
            ],
            recommendations=["Theo dõi diễn tiến và đi khám nếu triệu chứng nặng lên."],
            recommendation_evidence={"Theo dõi diễn tiến và đi khám nếu triệu chứng nặng lên.": ["c1"]},
            follow_up_plan="Theo dõi diễn tiến và đi khám nếu không cải thiện hoặc xuất hiện triệu chứng mới.",
            draft_response=(
                "Thông tin cho thấy bạn đang bị đau đầu cấp tính, mức độ nhẹ và hiện ổn định. "
                "Chưa thể xác định nguyên nhân chắc chắn qua trò chuyện; hãy theo dõi diễn tiến "
                "và đi khám ngay nếu xuất hiện dấu hiệu cảnh báo."
            ),
            evidence_ids=["c1"],
        )
        raw = draft.model_dump_json(exclude={"rag_sources", "safety_check", "error"})
        return evaluate_consultation(data, rag=evidence,
            generate_json=lambda *_args, **_kwargs: raw)

    api.run_consultation = consultation
    api.IntakeRag = lambda **_kwargs: None
    api.generate_question = lambda intake, **_kwargs: (
        "Bạn đánh giá mức độ đau hiện tại như thế nào?"
        if any(item.key == "severity" for item in intake.selected)
        else "Bạn cho biết thời điểm bắt đầu và diễn tiến của cơn đau như thế nào?"
    )
    api.check_consultation = lambda *_args, **_kwargs: SafetyCheckResult(
        decision="PASS", reason="Synthetic evidence check", evidence_ids=["c1"]
    )

    graph = build_intake_graph(
        extract_json=extract_vietnamese,
        risk_json=screening,
        question_json=question_provider,
    )
    with TestClient(create_app(graph, database_path=":memory:")) as client:
        account = client.post("/auth/register", json={"name": "Synthetic Patient",
            "email": "synthetic@example.invalid", "password": "SyntheticPatient123!"})
        account.raise_for_status()
        created = client.post("/conversations").json()
        base = f"/conversations/{created['conversation']['conversation_id']}"
        turns = [
            ("msg_001", "Tôi bị đau đầu khoảng hai ngày."),
            ("msg_002", "Bắt đầu từ hôm qua, diễn tiến không thay đổi, đau vùng trán, không có triệu chứng kèm, không có yếu tố làm nặng hoặc giảm."),
        ]
        for message_id, content in turns:
            response = client.post(base + "/messages", json={"message_id": message_id, "content": content})
            payload = response.json()
            if response.status_code != 200 or payload.get("output", {}).get("status") == "FAILED":
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            print(f"\nUSER: {content}\nAI: {payload['output'].get('response_text')}\nNEXT: {payload['output'].get('next_action')}")

        response = client.post(base + "/consultation")
        payload = response.json()
        if response.status_code != 200:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        print(f"\nAGENT 2 (lần 1): {payload['status']}\nAI: {payload.get('draft_response')}\nREQUIREMENTS: {[item['key'] for item in payload['requirements']]}")

        content = "Mức độ đau nhẹ."
        response = client.post(base + "/messages", json={"message_id": "msg_003", "content": content})
        payload = response.json()
        print(f"\nUSER: {content}\nAI: {payload['output'].get('response_text')}\nNEXT: {payload['output'].get('next_action')}")

        response = client.post(base + "/consultation")
        payload = response.json()
        print("\nAGENT 2 (lần 2 - kết luận):")
        print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
