import json
import pytest

from fastapi.testclient import TestClient
from tests.api_helpers import login_patient

from medical_chatbot import api
from medical_chatbot.api import create_app
from medical_chatbot.agents.intake.graph import build_intake_graph
from medical_chatbot.rag import RagResult
from medical_chatbot.schemas.consultation import ConsultationOutput
from medical_chatbot.schemas.requirements import Requirement
from medical_chatbot.schemas.safety import SafetyCheckResult
from medical_chatbot.schemas.risk import ProcessingError
from tests.unit.test_intake_flow import extraction, screening


@pytest.mark.parametrize("mode", ["atlas", "web", "invalid_review"])
def test_api_runs_actual_agents_from_intake_through_evidence_review_and_safety(monkeypatch, tmp_path, mode):
    """Only model responses/retrieval are synthetic; actual agents and API stay active."""
    from medical_chatbot.agents.consultation import evaluator
    from medical_chatbot.agents.intake import question_generator
    from tests.unit.test_consultation import answer, audit, evidence_review, rag, requirement
    requests, retrievals, model_tasks = [], [], []
    def extract(payload):
        msg, cases = payload["new_message"], payload["clinical_state"]["cases"]
        result = dict(case_result=dict(resolution="OLD_CASE", target_case_id=cases[0]["case_id"])
                      if cases else dict(resolution="NEW_CASE", new_problem="đau đầu"), facts=[])
        source = dict(message_id=msg["message_id"], source_text=msg["content"])
        if msg["message_id"] == "m2":
            for key, value in (("onset", "hôm qua"), ("duration", "một ngày"), ("course", "không thay đổi"),
                               ("location", "trán"), ("character", "âm ỉ"), ("associated_symptoms", None),
                               ("aggravating_factors", None), ("relieving_factors", None)):
                result["facts"].append(dict(field="present_illness." + key, key=key, value=value,
                    status="ABSENT" if value is None else "PRESENT", source=source))
        elif msg["message_id"] == "m3":
            result["facts"].append(dict(field="present_illness.severity", key="severity", value="nhẹ",
                                         status="PRESENT", source=source))
        return json.dumps(result)
    def model(payload, **kwargs):
        if "approved_scopes" in payload:
            scopes = payload["approved_scopes"]
            severity = any(s.get("requirement", {}).get("key") == "severity" for s in scopes)
            return json.dumps(dict(question="Đau ảnh hưởng sinh hoạt thế nào?" if severity else
                "Bạn bắt đầu đau từ khi nào và đã kéo dài bao lâu?", scope_ids=payload["approved_scope_ids"]))
        task = payload["task"]
        model_tasks.append(task)
        cid = payload.get("documents", [{}])[0].get("chunk_id", "c1") if task == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE" else None
        if task == "REVIEW_RETRIEVED_MEDICAL_EVIDENCE":
            if mode == "web" and cid == "c1":
                result = evidence_review(management_support=[], decision_criteria=[
                    requirement("duration", "present_illness.duration") |
                    {"reason": "Cần biết tổng thời gian triệu chứng để đánh giá."}])
            else:
                result = evidence_review(decision_criteria=[requirement("severity", "present_illness.severity") |
                    {"reason": "Cần biết mức độ đau và ảnh hưởng tới sinh hoạt để đánh giá."}])
        elif task == "PLAN_MISSING_MEDICAL_EVIDENCE_SEARCH":
            result = {"search_query": "synthetic headache care guidance"}
        elif task == "REVIEW_MEDICAL_CONSULTATION_DRAFT":
            cid = payload["documents"][0]["chunk_id"]
            result = audit(claims=payload["claims"])
            next(c for c in result["checks"] if c["claim_id"] == "quality:patient_findings")["evidence_ids"] = ["m1", "m2", "m3"]
            if mode == "invalid_review":
                result["checks"][0]["evidence_ids"] = ["unavailable_chunk"]
        else:
            cid = payload["rag"]["sources"][0]["chunk_id"]
            result = answer()
        encoded = json.dumps(result)
        return encoded.replace('"c1"', json.dumps(cid)) if cid else encoded
    class Retrieval:
        def assess(self, *_args, **kwargs):
            source = "WEB" if kwargs.get("force_web") else "ATLAS"
            retrievals.append(source)
            result = rag()
            if source == "WEB":
                result = RagResult.model_validate_json(result.model_dump_json().replace('"c1"', '"web1"'))
                result.retrieval_source = "WEB"
            return result
    monkeypatch.setattr(api, "IntakeRag", lambda **kwargs: Retrieval())
    monkeypatch.setattr(evaluator, "gemini_generate", model)
    monkeypatch.setattr(question_generator, "gemini_generate", model)
    graph = build_intake_graph(extract_json=extract, risk_json=screening, question_json=model)
    with TestClient(create_app(graph, database_path=":memory:")) as client:
        login_patient(client)
        def post(path, body=None):
            response = client.post(path, json=body) if body is not None else client.post(path)
            requests.append(dict(path=path, input=body, http_status=response.status_code, response=response.json()))
            assert response.status_code in (200, 201)
            return response.json()
        created = post("/conversations", {"patient_id": "synthetic_full_agents"})
        url = "/conversations/" + created["conversation"]["conversation_id"]
        first = post(url + "/messages", dict(message_id="m1", content="Tôi bị đau đầu."))
        second = post(url + "/messages", dict(message_id="m2", content=(
            "Bắt đầu hôm qua, kéo dài một ngày, không thay đổi, đau âm ỉ ở trán. Không triệu chứng kèm, "
            "không thấy yếu tố làm nặng hoặc giảm.")))
        assert first["output"]["next_action"] == "ASK_MORE"
        assert second["output"]["next_action"] == "PASS_TO_AGENT_2"
        extra = post(url + "/consultation")
        assert extra["status"] == "NEED_MORE_INFO" and extra["draft_response"]
        assert extra["requirements"][0]["key"] == "severity"
        third = post(url + "/messages", dict(message_id="m3", content="Đau nhẹ, tôi vẫn sinh hoạt bình thường."))
        assert third["output"]["next_action"] == "PASS_TO_AGENT_2"
        before = client.get(url).json()
        final = post(url + "/consultation")
        after = client.get(url).json()
        timeline = client.get("/health-profile/history").json()
        assert timeline["total_conversations"] == 1
        visit, = timeline["visits"]
        assert any(fact["author"] == "USER" and fact["message_id"] == "m2" for fact in visit["facts"])
        assert visit["case_id"] == after["conversation"]["clinical_state"]["current_case_id"]
        assert after["facts"] == before["facts"]
        if mode == "invalid_review":
            assert final["status"] == "FAILED" and final["draft_response"] is None
            assert final["error"]["stage"] == "conclusion_review"
            assert not final["doctor_handoff"] and after["conversation"]["messages"] == before["conversation"]["messages"]
            assert visit["assessment"] is None
        else:
            assert final["status"] == "READY_FOR_REVIEW" and final["draft_response"]
            assert final["safety_check"]["decision"] == "PASS"
            assert final["conclusion_review"]["decision"] == "PASS"
            assert after["conversation"]["messages"][-1]["content"] == final["draft_response"]
            assert visit["assessment"]["text"] == final["draft_response"]
            assert visit["assessment"]["sources"] == final["rag_sources"]
            assert visit["assessment"]["message_id"] == after["conversation"]["messages"][-1]["message_id"]
        assert retrievals == (["ATLAS", "WEB", "ATLAS", "WEB"] if mode == "web" else ["ATLAS", "ATLAS"])
        report = dict(scope="Synthetic model/retrieval; real Agent 1/2/3 code and HTTP handlers; not clinical validation",
                      mode=mode, requests=requests, retrievals=retrievals, model_tasks=model_tasks, final_session=after)
        path = tmp_path / (mode + ".json")
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("ACCEPTANCE_REPORT=" + str(path))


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
        login_patient(client)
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
        login_patient(client)
        created = client.post("/conversations", json={"patient_id": "retry-test"}).json()
        url = f"/conversations/{created['conversation']['conversation_id']}"
        result = client.post(url + "/consultation").json()
        assert result["status"] == "FAILED"
        assert result["purpose"] == "USER_CONCLUSION"
        assert not result["doctor_handoff"]
        assert result["error"]["retryable"]


@pytest.mark.parametrize("danger", [False, True])
def test_doctor_summary_api_preserves_waiting_state_and_does_not_run_clinical_tools(monkeypatch, danger):
    from medical_chatbot.storage import LocalStore
    from tests.unit.test_intake_flow import graph
    store = LocalStore(":memory:")
    def risk(payload):
        if payload["new_message"]["message_id"] == "u1":
            if danger:
                return screening(payload, result="DANGEROUS", emergency=True)
            return screening(payload, doctor_request=dict(message_id="u1", source_text="doctor"))
        return screening(payload)
    def forbidden(*_args, **_kwargs):
        pytest.fail("Doctor summaries must not use RAG, web search or Agent 3")
    class Service:
        assess = forbidden
    monkeypatch.setattr(api, "IntakeRag", lambda **_kwargs: Service())
    monkeypatch.setattr(api, "check_consultation", forbidden)
    with TestClient(create_app(graph(risk_json=risk), storage=store)) as client:
        login_patient(client)
        cid = client.post("/conversations", json={"patient_id": "summary-regression"}).json()["conversation"]["conversation_id"]
        url = f"/conversations/{cid}"
        first = client.post(url + "/messages", json=dict(message_id="u1", content="headache for two days, want doctor")).json()
        follow_up = client.post(url + "/messages", json=dict(message_id="u2", content=(
            "started yesterday unchanged; forehead, no other symptoms, nothing makes it worse, nothing relieves it"))).json()
        before = client.get(url).json()
        result = client.post(url + "/consultation")
        assert result.status_code == 200
        output = result.json()
        assert output["purpose"] == "DOCTOR_SUMMARY" and output["summary"]
        assert not output["confirmed_findings"] and output["safety_check"] is None
        assert not output["recommendations"] and not output["rag_sources"]
        assert output["status"] == "HANDOFF_DOCTOR" and output["draft_response"] is None
        after = client.get(url).json()
        assert after["conversation"]["messages"] == before["conversation"]["messages"]
        assert after["facts"] == before["facts"] and after["conflicts"] == before["conflicts"]
        case = after["conversation"]["clinical_state"]["cases"][0]
        assert case["workflow"]["status"] == "WAITING_DOCTOR" and case["response_mode"] == "AI_ACTIVE"
        assert bool(follow_up["output"]["risk_warning"]) is danger
        assert after["risk_by_case"] == before["risk_by_case"]
        case_id = case["case_id"]
        internal = store.get("doctor_summaries", (cid, case_id))
        assert internal["confirmed_findings"]
        assert internal["summary"] not in result.text
        assert store.get("consultation_replies", cid) == output
        notification = store.get("doctor_notifications", (cid, case_id, "u1"))
        assert notification["reason"] == ("DANGER" if danger else "USER_REQUEST")
        assert first["output"]["next_action"] == ("EMERGENCY" if danger else "HANDOFF_DOCTOR")


def test_unknown_conflict_reply_api_stores_other_facts_and_an_ai_reply(monkeypatch):
    from medical_chatbot.agents.intake import input_processor
    from medical_chatbot.agents.intake.graph import IntakeSession
    from medical_chatbot.storage import LocalStore
    from tests.unit.test_state_merger import run, extraction_context
    from tests.unit.test_intake_flow import graph
    accepted = run(value="two days")
    pending = run(accepted.state, value="three days", text="three days", facts=accepted.facts)
    conversation, _ = extraction_context()
    conversation.clinical_state = pending.state
    conversation.messages[-1].asked_requirements = []
    session = IntakeSession(conversation=conversation, facts=pending.facts, conflicts=pending.conflicts)
    store = LocalStore(":memory:")
    store.put("sessions", conversation.conversation_id, session.model_dump(mode="json"))
    calls = []
    def provider(payload, **kwargs):
        calls.append(payload)
        message = payload["new_message"]
        return json.dumps(dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"),
            facts=[dict(field="patient_info.age", key="age", value=30, status="PRESENT",
                        source=dict(message_id=message["message_id"], source_text="Tôi 30 tuổi"))],
            unavailable_answers=[dict(key="duration", target_case_id="c1", status="UNKNOWN",
                        source=dict(message_id=message["message_id"], source_text="Tôi không rõ"))]))
    monkeypatch.setattr(input_processor, "gemini_generate", provider)
    with TestClient(create_app(graph(extract_json=None), storage=store)) as client:
        owner_id = login_patient(client)
        store.put("conversation_owners", (conversation.conversation_id,), owner_id)
        url = f"/conversations/{conversation.conversation_id}"
        response = client.post(url + "/messages", json=dict(message_id="u2", content="Tôi không rõ. Tôi 30 tuổi."))
        assert response.status_code == 200
        result = response.json()
        assert result["output"]["status"] == "COMPLETED" and result["output"]["response_text"]
        assert not result["processing_errors"] and len(calls) == 2
        saved = client.get(url).json()
        assert saved["conversation"]["clinical_state"]["patient_info"]["age"] == 30
        assert saved["conversation"]["clinical_state"]["cases"][0]["present_illness"]["duration"] == "two days"
        assert saved["conflicts"] == [c.model_dump(mode="json") for c in pending.conflicts]
        assert saved["conversation"]["messages"][-1]["role"] == "AI"
        assert saved["conversation"]["messages"][-1]["content"] == result["output"]["response_text"]


@pytest.mark.parametrize("blocks", [False, True])
def test_conflict_unknown_api_survives_restart_and_routes_by_evidence_impact(monkeypatch, tmp_path, blocks):
    from medical_chatbot.agents.consultation import evaluator
    from medical_chatbot.agents.intake.graph import IntakeSession
    from medical_chatbot.storage import LocalStore
    from tests.unit.test_state_merger import conflict_context
    from tests.unit.test_intake_flow import graph
    from tests.unit.test_consultation import conflict_answer, evidence_review, model_for, rag, requirement
    conversation, _, prior = conflict_context()
    session = IntakeSession(conversation=conversation, facts=prior.facts, conflicts=prior.conflicts)
    db_path = str(tmp_path / "conflict.sqlite3")
    store = LocalStore(db_path)
    store.put("sessions", conversation.conversation_id, session.model_dump(mode="json"))
    def extract(payload):
        message = payload["new_message"]
        data = dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[])
        source = dict(message_id=message["message_id"], source_text=message["content"])
        if message["message_id"] == "u2":
            data["conflict_answers"] = [dict(conflict_id=payload["last_question"]["asked_conflicts"][0],
                                             action="UNKNOWN", source=source)]
            data["facts"] = [dict(field="patient_info.age", key="age", value=30, status="PRESENT", source=source)]
        else:
            for key, value in (("onset", "hôm qua"), ("duration", "một ngày"), ("course", "không thay đổi"),
                               ("severity", "nhẹ")):
                data["facts"].append(dict(field="present_illness." + key, key=key, value=value,
                                          status="PRESENT", source=source))
            for key in ("associated_symptoms", "aggravating_factors", "relieving_factors"):
                data["facts"].append(dict(field="present_illness." + key, key=key, value=None,
                                          status="ABSENT", source=source))
        return json.dumps(data)
    retrievals, tasks = [], []
    class Service:
        def assess(self, *args, **kwargs):
            assert args[0].clinical_state.cases[0].present_illness.location is None
            retrievals.append("ATLAS")
            return rag()
    draft = conflict_answer(blocks, prior.conflicts[0].proposed.fact_id)
    def model(payload, **kwargs):
        tasks.append(payload["task"])
        return model_for(draft, evidence_review(decision_criteria=[
            requirement("duration", "present_illness.duration")]))(payload, **kwargs)
    monkeypatch.setattr(api, "IntakeRag", lambda **kwargs: Service())
    monkeypatch.setattr(evaluator, "gemini_generate", model)
    url = "/conversations/" + conversation.conversation_id
    with TestClient(create_app(graph(extract_json=extract), storage=store)) as client:
        owner_id = login_patient(client)
        store.put("conversation_owners", (conversation.conversation_id,), owner_id)
        first = client.post(url + "/messages", json=dict(message_id="u2", content="Tôi không nhớ. Tôi 30 tuổi."))
        assert first.status_code == 200 and first.json()["output"]["status"] == "COMPLETED"
        saved = client.get(url).json()
        assert saved["conflicts"][0]["clarification_status"] == "UNKNOWN"
        assert not saved["conversation"]["messages"][-1]["asked_conflicts"]
        assert saved["conversation"]["messages"][-2]["conflict_answers"][0]["action"] == "UNKNOWN"
    second_store = LocalStore(db_path)
    with TestClient(create_app(graph(extract_json=extract), storage=second_store)) as client:
        login_patient(client)
        assert client.get(url).json() == saved
        body = dict(message_id="u3", content="Bắt đầu hôm qua, một ngày, đau nhẹ, không thay đổi; không triệu chứng kèm, không yếu tố làm tăng giảm.")
        second = client.post(url + "/messages", json=body).json()
        assert second["output"]["next_action"] == "PASS_TO_AGENT_2"
        assert second["session"]["conflicts"][0]["clarification_status"] == "UNKNOWN"
        before = client.get(url).json()
        result = client.post(url + "/consultation").json()
        assert result["status"] == ("HANDOFF_DOCTOR" if blocks else "READY_FOR_REVIEW")
        assert not result["requirements"] and result["uncertainties"]
        assert result["conflict_impacts"][0]["blocks_conclusion"] == blocks
        assert result["conflict_input_hash"] and result["draft_response"]
        assert retrievals == ["ATLAS"]
        completed = client.get(url).json()
        assert len(completed["conversation"]["messages"]) == len(before["conversation"]["messages"]) + 1
        assert completed["conversation"]["messages"][-1]["content"] == result["draft_response"]
        assert completed["conflicts"] == before["conflicts"] and completed["facts"] == before["facts"]
        notification = second_store.get("doctor_notifications", (conversation.conversation_id, "c1", "u3"))
        if blocks:
            assert result["safety_check"] is None
            assert notification["reason"] == "CLINICAL_REVIEW" and notification["status"] == "PENDING"
            summary = client.post(url + "/consultation").json()
            assert summary["purpose"] == "DOCTOR_SUMMARY" and summary["status"] == "HANDOFF_DOCTOR"
            assert not summary["confirmed_findings"] and summary["draft_response"] is None
            assert second_store.get("doctor_notifications", (conversation.conversation_id, "c1", "u3")) == notification
            assert client.get(url).json()["conversation"]["messages"] == completed["conversation"]["messages"]
        else:
            assert notification is None and result["safety_check"]["decision"] == "PASS"
            assert "REVIEW_MEDICAL_CONSULTATION_DRAFT" in tasks
            assert draft["uncertainties"][0] in result["draft_response"]
        transcript = dict(synthetic_providers=True, blocks_conclusion=blocks,
            inputs=[dict(message_id="u2", content="Tôi không nhớ. Tôi 30 tuổi."), body],
            first_response=first.json(), second_response=second, consultation=result)
        report = tmp_path / f"conflict_impact_{blocks}.json"
        report.write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf8")
        print("CONFLICT_API_REPORT=" + str(report))


@pytest.mark.parametrize("danger", [False, True])
def test_unknown_conflict_then_unrelated_course_answer_never_clears_it_or_reasks(danger):
    from medical_chatbot.agents.intake.graph import IntakeSession, run_turn
    from medical_chatbot.schemas.risk import RiskResult
    from tests.unit.test_state_merger import conflict_context
    from tests.unit.test_intake_flow import graph, message
    conversation, _, prior = conflict_context()
    session = IntakeSession(conversation=conversation, facts=prior.facts, conflicts=prior.conflicts)
    if danger:
        session.conversation.clinical_state.cases[0].workflow.status = "WAITING_DOCTOR"
        session.risk_by_case["c1"] = RiskResult(assessment_source="LLM_SCREENING", assessment_status="ASSESSED",
            result="DANGEROUS", reason="Synthetic pending danger", signals=[dict(description="Synthetic danger",
                source=dict(message_id="m1", source_text="đau ở trán"))])
    def extract(payload):
        current = payload["new_message"]
        source = dict(message_id=current["message_id"], source_text=current["content"])
        data = dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[])
        if current["message_id"] == "u2":
            data["conflict_answers"] = [dict(conflict_id=payload["last_question"]["asked_conflicts"][0],
                                             action="UNKNOWN", source=source)]
        else:
            data["facts"] = [dict(field="present_illness.course", key="course", value="không thay đổi",
                                   status="PRESENT", source=source)]
        return json.dumps(data)
    flow = graph(extract_json=extract)
    for mid, content in (("u2", "Tôi không nhớ."), ("u3", "Diễn tiến không thay đổi.")):
        result = run_turn(flow, session, message(content, mid))
        assert result.output.status == "COMPLETED" and result.output.next_action == "ASK_MORE"
        assert not result.session.conversation.messages[-1].asked_conflicts
        assert result.session.conflicts[0].clarification_status == "UNKNOWN"
        assert result.session.conversation.clinical_state.cases[0].present_illness.location == "trán"
        assert bool(result.output.risk_warning) is danger
        if danger:
            assert result.output.risk.result == "DANGEROUS"
        session = result.session


def test_unchanged_course_cannot_clear_an_unanswered_location_conflict():
    from medical_chatbot.agents.intake.graph import IntakeSession, run_turn
    from tests.unit.test_state_merger import conflict_context
    from tests.unit.test_intake_flow import graph, message
    conversation, _, prior = conflict_context()
    session = IntakeSession(conversation=conversation, facts=prior.facts, conflicts=prior.conflicts)
    def extract(payload):
        current = payload["new_message"]
        return json.dumps(dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[dict(
            field="present_illness.course", key="course", value="không thay đổi", status="PRESENT",
            source=dict(message_id=current["message_id"], source_text=current["content"]))]))
    asked = []
    def question(payload):
        asked.extend(payload["conflicts"])
        return json.dumps(dict(question="Đau ở trán, gáy hay cả hai nơi?",
            scope_ids=payload["approved_scope_ids"]))
    result = run_turn(graph(extract_json=extract, question_json=question), session,
                      message("Diễn tiến không thay đổi.", "u2"))
    assert result.output.status == "COMPLETED" and result.session.conflicts == session.conflicts
    assert [item["proposed"]["fact_id"] for item in asked] == [prior.conflicts[0].proposed.fact_id]
    assert result.session.conversation.messages[-1].asked_conflicts == [prior.conflicts[0].proposed.fact_id]
    assert result.session.conversation.clinical_state.cases[0].present_illness.course == "không thay đổi"


def test_failed_conflict_question_retry_records_scope_only_when_delivered():
    from medical_chatbot.agents.intake.graph import IntakeSession, retry_question, run_turn
    from tests.unit.test_state_merger import conflict_context
    from tests.unit.test_intake_flow import graph, message
    conversation, _, prior = conflict_context()
    session = IntakeSession(conversation=conversation, facts=prior.facts, conflicts=prior.conflicts)
    extract = lambda _: json.dumps(dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"), facts=[]))
    failed = run_turn(graph(extract_json=extract, question_json=lambda _: "invalid"), session,
                      message("Tôi 30 tuổi.", "u2"))
    assert failed.output.status == "FAILED" and failed.session.conversation.messages[-1].role == "USER"
    question_json = lambda payload: json.dumps(dict(question="Bạn xác nhận vị trí đau được không?",
                                                    scope_ids=payload["approved_scope_ids"]))
    retried = retry_question(failed.session, "u2", question_json=question_json)
    assert retried.output.status == "COMPLETED"
    assert retried.session.conversation.messages[-1].asked_conflicts == [prior.conflicts[0].proposed.fact_id]
    assert retried.session.facts == session.facts and retried.session.conflicts == session.conflicts
    assert sum(m.message_id == "u2" for m in retried.session.conversation.messages) == 1


@pytest.mark.parametrize("status,retryable,code", [(429, True, "PROVIDER"), (400, False, "PROVIDER"), (None, True, "INTERNAL")])
def test_consultation_question_failure_keeps_requirements_and_retry_is_not_duplicated(monkeypatch, status, retryable, code):
    from medical_chatbot.agents.intake.question_generator import QuestionGenerationError
    from tests.unit.test_intake_flow import graph
    def consult(data, **kwargs):
        return ConsultationOutput(status="NEED_MORE_INFO", summary="Cần biết mức độ triệu chứng.",
            requirements=[Requirement(key="severity", target="present_illness.severity",
                target_case_id=data.clinical_state.current_case_id, priority="HIGH", blocking=True,
                source="AGENT_2", reason="Mức độ ảnh hưởng sinh hoạt?", evidence_ids=["c1"])])
    monkeypatch.setattr(api, "run_consultation", consult)
    monkeypatch.setattr(api, "IntakeRag", lambda **kwargs: None)
    with TestClient(create_app(graph(), database_path=":memory:")) as client:
        login_patient(client)
        cid=client.post('/conversations',json={'patient_id':'synthetic_question_error'}).json()['conversation']['conversation_id']
        url='/conversations/'+cid
        client.post(url+'/messages',json={'message_id':'u1','content':'I have had a headache for two days.'})
        before=client.get(url).json()
        def fail(*args, **kwargs):
            if status is None:
                raise RuntimeError("PRIVATE_PROVIDER_TEXT")
            raise QuestionGenerationError(f"Gemini request failed (HTTP {status})",retryable=retryable)
        monkeypatch.setattr(api,'generate_question',fail)
        response=client.post(url+'/consultation')
        assert response.status_code==200
        result=response.json()
        assert result['status']=='FAILED' and result['error']['stage']=='question'
        assert result['error']['code']==code and result['error']['retryable'] is retryable
        assert 'PRIVATE_PROVIDER_TEXT' not in response.text
        assert result['draft_response'] is None and not result['doctor_handoff']
        saved=client.get(url).json()
        assert saved['conversation']['messages']==before['conversation']['messages']
        assert saved['facts']==before['facts']
        req=next(q for q in saved['conversation']['clinical_state']['cases'][0]['missing_information'] if q['key']=='severity')
        assert req['status']=='MISSING' and req['asked_count']==0
        monkeypatch.setattr(api,'generate_question',lambda *args,**kwargs:'Triệu chứng ảnh hưởng sinh hoạt ra sao?')
        result=client.post(url+'/consultation').json()
        assert result['status']=='NEED_MORE_INFO'
        saved=client.get(url).json()
        assert len(saved['conversation']['messages'])==len(before['conversation']['messages'])+1
        assert saved['facts']==before['facts']
        req=next(q for q in saved['conversation']['clinical_state']['cases'][0]['missing_information'] if q['key']=='severity')
        assert req['asked_count']==1
