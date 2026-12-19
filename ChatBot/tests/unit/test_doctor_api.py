"""Real API/auth/storage/state transitions; only intake model responses are synthetic."""
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from medical_chatbot.api import create_app
from medical_chatbot.auth import Register, create_account
from medical_chatbot.agents.intake.graph import DANGER_WARNING, build_intake_graph
from medical_chatbot.agents.intake.risk_assessor import requests_doctor
from medical_chatbot.storage import LocalStore, StorageError

PASSWORD = "SyntheticDoctor123!"


@pytest.fixture(scope="module")
def accounts():
    store = LocalStore(":memory:")
    records = {}
    with store.transaction():
        for name, role in (("doctor", "DOCTOR"), ("second", "DOCTOR"), ("patient", "PATIENT")):
            email = name + "@synthetic.example"
            create_account(store, Register(name=name, email=email, password=PASSWORD), role)
            records[name] = store.get("auth_users", (email,))
    store.close()
    return records


def workflow(calls):
    def screen(payload):
        calls.append(("screen", payload))
        message = payload["new_message"]
        text = message["content"]
        if text == "Tôi muốn gặp bác sĩ để tư vấn.":
            return "invalid screening response"
        source = dict(message_id=message["message_id"], source_text=text)
        return json.dumps(dict(result="DANGEROUS" if "khó thở" in text or "choáng" in text else "SAFE",
            reason="Synthetic screening only", emergency="khó thở" in text, evidence=[source],
            doctor_request=source if "gặp bác sĩ" in text else None))
    def extract(payload):
        calls.append(("extract", payload))
        cases = payload["clinical_state"]["cases"]
        message = payload["new_message"]
        if message["content"] in {"Tôi muốn gặp bác sĩ.", "Tôi muốn gặp bác sĩ để tư vấn.",
                                  "Toi muon gap bac si.", "Tôi đang choáng."}:
            return json.dumps({"case_result": {"resolution": "UNCERTAIN"}})
        if message["content"] == "Tôi đang khó thở.":
            return "invalid JSON"
        resolution = (dict(resolution="OLD_CASE", target_case_id=payload["clinical_state"]["current_case_id"])
                      if cases and message["content"] != "Tôi đau đầu từ hôm qua."
                      else dict(resolution="NEW_CASE", new_problem="đau đầu"))
        facts = []
        if "hôm qua" in message["content"]:
            facts.append(dict(field="present_illness.onset", key="onset", value="hôm qua", status="PRESENT",
                source=dict(message_id=message["message_id"], source_text="hôm qua")))
        return json.dumps(dict(case_result=resolution, facts=facts))
    def question(payload):
        calls.append(("question", payload))
        return json.dumps(dict(question="Bạn có thể cho biết thời điểm bắt đầu và thời gian kéo dài không?",
                              scope_ids=[s["id"] for s in payload["approved_scopes"]]))
    return build_intake_graph(extract_json=extract, risk_json=screen, question_json=question)


@pytest.fixture
def rig(tmp_path, accounts):
    path = str(tmp_path / "doctor.sqlite3")
    store = LocalStore(path)
    with store.transaction():
        for account in accounts.values():
            store.put("auth_users", (account["email"],), account)
    calls = []
    with TestClient(create_app(workflow(calls), storage=store)) as client:
        patient = TestClient(client.app)
        rig = SimpleNamespace(client=client, patient=patient, store=store, calls=calls, path=path, accounts=accounts)
        try:
            login(rig, "patient", client=patient)
            yield rig
        finally:
            patient.close()


def login(rig, name="doctor", client=None):
    client = client or rig.client
    response = client.post("/auth/login", json=dict(email=rig.accounts[name]["email"], password=PASSWORD))
    assert response.status_code == 200
    return response.json()["user"]["id"]


def start(rig, danger=False):
    session = rig.patient.post("/conversations", json=dict(patient_id="synthetic_doctor_flow")).json()
    cid = session["conversation"]["conversation_id"]
    content = "Tôi bị đau đầu và khó thở." if danger else "Tôi bị đau đầu, muốn gặp bác sĩ."
    first = rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u1", content=content))
    assert first.status_code == 200 and first.json()["output"]["next_action"] in {"HANDOFF_DOCTOR", "EMERGENCY"}
    case_id = first.json()["session"]["conversation"]["clinical_state"]["current_case_id"]
    return cid, case_id, f"/doctor/conversations/{cid}/cases/{case_id}"


def doctor_message(client, path, message_id="d1"):
    body = dict(message_id=message_id, content="Bác sĩ đã trao đổi và ghi nhận diễn tiến. Cần theo dõi theo hướng dẫn đã thống nhất.")
    response = client.post(path + "/messages", json=body)
    assert response.status_code == 200
    return body, response.json()


@pytest.mark.parametrize(("content", "action", "reason"), [
    ("Tôi muốn gặp bác sĩ.", "HANDOFF_DOCTOR", "USER_REQUEST"),
    ("Tôi muốn gặp bác sĩ để tư vấn.", "HANDOFF_DOCTOR", "USER_REQUEST"),
    ("Toi muon gap bac si.", "HANDOFF_DOCTOR", "USER_REQUEST"),
    ("Tôi đang choáng.", "HANDOFF_DOCTOR", "DANGER"),
    ("Tôi đang khó thở.", "EMERGENCY", "DANGER"),
])
def test_first_message_reaches_doctor_queue_without_extracted_case(rig, content, action, reason):
    login(rig)
    cid = rig.patient.post("/conversations").json()["conversation"]["conversation_id"]
    url = f"/conversations/{cid}/messages"
    body = {"message_id": "u1", "content": content}
    response = rig.patient.post(url, json=body)
    assert response.status_code == 200
    result = response.json()
    assert result["output"]["next_action"] == action
    queue = rig.client.get("/doctor/notifications", params={"status": "PENDING"}).json()
    assert queue["total"] == 1
    item, = queue["items"]
    assert (item["conversation_id"], item["reason"]) == (cid, reason)
    case_id = item["case_id"]
    case, = result["session"]["conversation"]["clinical_state"]["cases"]
    assert case["case_id"] == case_id and case["chief_complaint"] is None
    assert case["workflow"]["status"] == "WAITING_DOCTOR"
    assert case["response_mode"] == "AI_ACTIVE"
    assert (result["output"]["risk_warning"] is not None) == (reason == "DANGER")
    if result["processing_errors"]:
        assert rig.patient.post(url + "/u1/retry", json={"retry_id": "r1"}).status_code == 409

    assert rig.patient.post(url, json=body).json() == result
    follow_up = rig.patient.post(url, json={"message_id": "u2", "content": "Tôi đau đầu từ hôm qua."}).json()
    assert follow_up["output"]["response_text"]
    assert (follow_up["output"]["risk_warning"] is not None) == (reason == "DANGER")
    updated, = follow_up["session"]["conversation"]["clinical_state"]["cases"]
    assert (updated["case_id"], updated["chief_complaint"]) == (case_id, "đau đầu")
    assert rig.client.get("/doctor/notifications").json()["total"] == 1
    accepted = rig.client.post(f"/doctor/conversations/{cid}/cases/{case_id}/accept")
    assert accepted.status_code == 200
    assert any(m["content"] == content for m in accepted.json()["conversation"]["messages"])
    assert rig.client.get("/doctor/notifications").json()["total"] == 0


@pytest.mark.parametrize("content", [
    "Tôi không muốn gặp bác sĩ.",
    "Tôi có cần gặp bác sĩ không?",
    "Tôi muốn gặp bác sĩ nhưng chưa muốn gửi yêu cầu.",
    "Tôi cần chuẩn bị gì trước khi đi khám?",
])
def test_direct_doctor_request_does_not_match_questions_or_negations(content):
    assert not requests_doctor(content)


def review_body(draft, action="RETURN_TO_AI"):
    return dict(draft_id=draft["draft_id"], action=action, content=dict(
        summary="Bản tóm tắt đã được bác sĩ kiểm tra và sửa.", conclusion="Nhận định do bác sĩ xác nhận.",
        instructions="Tiếp tục ghi nhận diễn tiến theo hướng dẫn của bác sĩ.", follow_up="Hỏi về thay đổi so với lần trao đổi trước."))


def test_admin_oversight_reads_saved_history_and_handoffs_with_role_checks(rig):
    cid, case_id, doctor_path = start(rig, danger=True)
    base = f"/admin/conversations/{cid}"
    paths = ["/admin/conversations", base, base + "/messages", base + "/handoffs"]
    for url in paths:
        assert rig.client.get(url).status_code == 401
        assert rig.patient.get(url).status_code == 403
    doctor_id = login(rig)
    for url in paths:
        assert rig.client.get(url).status_code == 403
    assert rig.client.post(doctor_path + "/accept").status_code == 200
    body, _ = doctor_message(rig.client, doctor_path)
    client = rig.client
    with rig.store.transaction():
        admin = Register(name="Admin Test", email="admin-history@synthetic.example", password=PASSWORD)
        create_account(rig.store, admin, "ADMIN")
        rig.store.put("consultation_replies", cid, {
            "purpose": "DOCTOR_SUMMARY", "status": "HANDOFF_DOCTOR", "summary": "PRIVATE DOCTOR SUMMARY",
        })
        rig.store.put("patient_consultation_replies", (cid,), {
            "purpose": "USER_CONCLUSION", "status": "READY_FOR_REVIEW", "summary": "Saved user conclusion",
            "safety_check": {"decision": "PASS"}, "rag_sources": [{"chunk_id": "doc-1", "source": "guide.pdf", "pages": [4]}],
        })
        reply = rig.store.get("replies", (cid, "u1"))
        reply["result"]["processing_errors"] = [
            {"stage": "question", "code": "TIMEOUT", "message": "Request timed out", "retryable": True}
        ]
        rig.store.put("replies", (cid, "u1"), reply)
        rig.store.put("retry_counts", (cid, "u1"), 1)
    assert client.post("/auth/login", json={"email": admin.email, "password": PASSWORD}).status_code == 200
    calls = len(rig.calls)
    row = client.get(paths[0], params={"status": "CONSULTING", "danger": True, "limit": 1}).json()["items"][0]
    assert row["conversation_id"] == cid and row["danger"] is True
    assert "messages" not in row and row["message_count"] >= 2
    local_day = datetime.fromisoformat(row["updated_at"]).astimezone(timezone(timedelta(hours=7))).date()
    params = {"patient_id": row["patient_id"], "date_from": str(local_day), "date_to": str(local_day)}
    assert client.get(paths[0], params=params).json()["total"] == 1
    assert client.get(paths[0], params={**params, "offset": 1}).json() == {"items": [], "total": 1}
    assert client.get(paths[0], params={**params, "patient_id": "another-patient"}).json()["total"] == 0
    assert client.get(paths[0], params={**params, "date_to": "2000-01-01"}).status_code == 422
    detail = client.get(base)
    assert detail.headers["Cache-Control"] == "no-store"
    assert detail.json()["cases"][0]["case_id"] == case_id
    assert detail.json()["consultation"]["sources"][0]["pages"] == [4]
    assert "PRIVATE DOCTOR SUMMARY" not in detail.text
    first = client.get(base + "/messages?limit=1").json()
    assert first["items"][0]["role"] == "USER"
    assert first["items"][0]["retry_count"] == 1
    assert first["items"][0]["processing_errors"][0]["code"] == "TIMEOUT"
    last = client.get(base + "/messages", params={"offset": first["total"] - 1}).json()["items"][0]
    assert last["content"] == body["content"] and last["doctor_id"] == doctor_id
    notice = client.get(base + "/handoffs").json()["items"][0]
    assert notice["status"] == "ACCEPTED" and notice["reason"] == "DANGER"
    assert notice["accepted_at"] and notice["doctor_id"] == doctor_id
    assert client.get("/admin/conversations/missing/messages").status_code == 404
    assert client.post(doctor_path + "/handoff", json={}).status_code == 422
    assert client.post(doctor_path + "/accept").status_code == 403
    assert len(rig.calls) == calls

    login(rig)
    draft = client.post(doctor_path + "/handoff-draft").json()
    assert client.post(doctor_path + "/handoff", json=review_body(draft)).status_code == 200
    assert client.post("/auth/login", json={"email": admin.email, "password": PASSWORD}).status_code == 200
    resolved = client.get(base + "/handoffs").json()["items"][0]
    assert resolved["status"] == "RESOLVED" and resolved["resolved_at"]


@pytest.mark.parametrize("danger", [False, True])
def test_complete_doctor_flow_persists_review_and_returns_to_ai_without_clearing_danger(rig, danger):
    client = rig.client
    cid, case_id, path = start(rig, danger)
    waiting = rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u2", content="Đau bắt đầu hôm qua."))
    assert waiting.status_code == 200 and waiting.json()["output"]["response_text"]
    if danger:
        assert DANGER_WARNING in waiting.json()["output"]["response_text"]
    doctor_id = login(rig)
    queue = client.get("/doctor/notifications").json()
    assert queue["total"] == 1
    assert queue["items"][0]["reason"] == ("DANGER" if danger else "USER_REQUEST")
    assert rig.patient.get(path + "/summary").status_code == 403
    internal = client.get(path + "/summary")
    assert internal.status_code == 200 and internal.json()["confirmed_findings"]
    assert internal.headers["Cache-Control"] == "no-store"
    baseline = len(rig.calls)
    accepted = client.post(path + "/accept")
    assert accepted.status_code == 200
    case = accepted.json()["conversation"]["clinical_state"]["cases"][0]
    assert case["response_mode"] == "DOCTOR_ACTIVE" and case["active_doctor_id"] == doctor_id
    assert case["workflow"]["status"] == "CONSULTING"
    assert client.post(path + "/accept").json() == accepted.json()
    body, message = doctor_message(client, path)
    assert message["doctor_id"] == doctor_id and message["role"] == "DOCTOR" and message["case_ids"] == [case_id]
    assert client.post(path + "/messages", json=body).json() == message
    before = client.get(f"/doctor/conversations/{cid}").json()
    draft = client.post(path + "/handoff-draft").json()
    assert body["content"] in draft["content"]["summary"] and "hôm qua" in draft["content"]["summary"]
    assert draft["clinical_state"] == before["conversation"]["clinical_state"]
    assert rig.patient.get(f"/conversations/{cid}").json() == before
    approved = client.post(path + "/handoff", json=review_body(draft))
    assert approved.status_code == 200 and len(rig.calls) == baseline
    result = approved.json()
    case = result["conversation"]["clinical_state"]["cases"][0]
    assert case["response_mode"] == "AI_ACTIVE" and case["active_doctor_id"] is None
    assert case["doctor_handoff"]["conclusion"] == "Nhận định do bác sĩ xác nhận."
    assert case["doctor_handoff"]["source_message_ids"] == ["d1"]
    assert case["risk_assessment"]["level"] == ("DANGEROUS" if danger else "NOT_ASSESSED")
    assert result["facts"] == before["facts"] and result["conflicts"] == before["conflicts"]
    assert client.post(path + "/handoff", json=review_body(draft)).status_code == 409
    assert client.get("/doctor/notifications?status=RESOLVED").json()["total"] == 1
    # A new API instance reads the doctor message and approved handoff from disk.
    restarted_store = LocalStore(rig.path)
    with TestClient(create_app(workflow(rig.calls), storage=restarted_store)) as restarted:
        login(rig, "patient", client=restarted)
        restored = restarted.get(f"/conversations/{cid}").json()
        restored_case = restored["conversation"]["clinical_state"]["cases"][0]
        assert restored_case["doctor_handoff"] is None
        assert restored_case["response_mode"] == "AI_ACTIVE"
        assert restored["facts"] == result["facts"]
        history = restarted.get(f"/conversations/{cid}/messages").json()
        assert sum(m["message_id"] == "d1" for m in history) == 1
        following = restarted.post(f"/conversations/{cid}/messages", json=dict(message_id="u3", content="Tình trạng chưa thay đổi."))
        assert following.status_code == 200 and following.json()["output"]["response_text"]
        assert following.json()["session"]["conversation"]["clinical_state"]["cases"][0]["doctor_handoff"] is None
        cached = restarted.post(f"/conversations/{cid}/messages",
                                json=dict(message_id="u3", content="Tình trạng chưa thay đổi."))
        assert cached.json() == following.json()
        if danger:
            assert DANGER_WARNING in following.json()["output"]["response_text"]
            assert "chờ bác sĩ" not in following.json()["output"]["response_text"]
            after_turn = following.json()["session"]["conversation"]["clinical_state"]["cases"][0]
            assert after_turn["workflow"]["status"] == "COLLECTING"
            summary = restarted.post(f"/conversations/{cid}/consultation")
            assert summary.status_code == 200 and summary.json()["purpose"] == "DOCTOR_SUMMARY"
            after_summary = restarted.get(f"/conversations/{cid}").json()["conversation"]["clinical_state"]["cases"][0]
            assert after_summary["workflow"] == after_turn["workflow"]
            assert after_summary["risk_assessment"]["level"] == "DANGEROUS"
            assert client.get("/doctor/notifications?status=PENDING").json()["total"] == 0
    extraction = next(p for name, p in reversed(rig.calls) if name == "extract")
    assert extraction["clinical_state"]["cases"][0]["doctor_handoff"]["conclusion"] == "Nhận định do bác sĩ xác nhận."


def test_patient_message_in_doctor_mode_is_saved_without_ai_reply_and_invalidates_the_draft(rig):
    cid, _, path = start(rig)
    login(rig)
    rig.client.post(path + "/accept")
    doctor_message(rig.client, path)
    draft = rig.client.post(path + "/handoff-draft").json()
    posted = rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u2", content="Đau từ hôm qua."))
    assert posted.status_code == 200 and posted.json()["output"]["status"] == "NO_REPLY"
    assert posted.json()["session"]["conversation"]["messages"][-1]["message_id"] == "u2"
    assert rig.client.post(path + "/handoff", json=review_body(draft)).status_code == 409
    current = rig.patient.get(f"/conversations/{cid}").json()
    assert current["conversation"]["clinical_state"]["cases"][0]["response_mode"] == "DOCTOR_ACTIVE"
    refreshed = rig.client.post(path + "/handoff-draft").json()
    assert rig.client.post(path + "/handoff", json=review_body(refreshed)).status_code == 200


@pytest.mark.parametrize("action", ["RETURN_TO_AI", "CLOSE_CASE", "CLEAR_DANGER"])
def test_only_explicit_clear_danger_clears_risk_and_new_danger_can_latch_again(rig, action):
    cid, case_id, path = start(rig, danger=True)
    login(rig)
    rig.client.post(path + "/accept")
    doctor_message(rig.client, path)
    draft = rig.client.post(path + "/handoff-draft").json()
    approved = rig.client.post(path + "/handoff", json=review_body(draft, action)).json()
    case = approved["conversation"]["clinical_state"]["cases"][0]
    assert case["risk_assessment"]["level"] == ("NOT_ASSESSED" if action == "CLEAR_DANGER" else "DANGEROUS")
    if action == "CLEAR_DANGER":
        assert case_id not in approved["risk_by_case"] and approved["latest_risk"]["result"] is None
        fresh = rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u2", content="Tôi lại khó thở và đau đầu."))
        assert fresh.json()["output"]["risk"]["result"] == "DANGEROUS"
        following = rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u3", content="Đau đầu chưa thay đổi."))
        assert following.json()["output"]["risk"]["result"] == "DANGEROUS"
        assert DANGER_WARNING in following.json()["output"]["response_text"]
        assert rig.client.get("/doctor/notifications").json()["total"] == 1
    if action == "CLOSE_CASE":
        assert case["status"] == "RESOLVED"
        assert rig.client.post(path + "/messages", json=dict(message_id="d2", content="New message")).status_code == 409
        reopened = rig.client.post(path + "/accept").json()
        assert reopened["conversation"]["clinical_state"]["cases"][0]["status"] == "ACTIVE"
        assert reopened["conversation"]["clinical_state"]["cases"][0]["risk_assessment"]["level"] == "DANGEROUS"


@pytest.mark.parametrize("role,status", [(None, 401), ("patient", 403)])
def test_doctor_endpoints_require_authenticated_doctor_role(rig, role, status):
    cid, _, path = start(rig)
    if role:
        login(rig, role)
    checks = [rig.client.get("/doctor/notifications"), rig.client.get(f"/doctor/conversations/{cid}"),
        rig.client.post(path + "/accept"), rig.client.post(path + "/messages", json=dict(message_id="d1", content="test")),
        rig.client.post(path + "/handoff-draft"),
        rig.client.post(path + "/handoff", json=review_body(dict(draft_id="unknown")))]
    assert [r.status_code for r in checks] == [status] * len(checks)


def test_role_revocation_is_checked_again_for_doctor_operations(rig):
    _, _, path = start(rig)
    login(rig)
    with rig.store.transaction():
        account = rig.store.get("auth_users", (rig.accounts["doctor"]["email"],))
        rig.store.put("auth_users", (account["email"],), {**account, "role": "PATIENT"})
    assert rig.client.post(path + "/accept").status_code == 403


def test_doctor_author_case_and_source_metadata_cannot_be_spoofed(rig):
    cid, _, path = start(rig)
    login(rig)
    assert rig.client.post(path + "/messages", json=dict(message_id="d1", content="test")).status_code == 409
    assert rig.client.post(path.replace("/cases/", "/cases/unknown_") + "/accept").status_code == 404
    rig.client.post(path + "/accept")
    assert rig.client.post(path + "/messages", json=dict(message_id="d1", content="test", doctor_id="fake")).status_code == 422
    assert rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u2", content="test", role="DOCTOR")).status_code == 422
    body, _ = doctor_message(rig.client, path)
    assert rig.client.post(path + "/messages", json={**body, "content": "changed"}).status_code == 409
    assert rig.patient.post(f"/conversations/{cid}/messages", json=body).status_code == 409
    draft = rig.client.post(path + "/handoff-draft").json()
    assert rig.client.post(path + "/handoff", json={**review_body(draft), "snapshot": draft["snapshot"]}).status_code == 422
    login(rig, "second")
    assert rig.client.post(path + "/accept").status_code == 409
    assert rig.client.post(path + "/messages", json=dict(message_id="d2", content="test")).status_code == 409
    assert rig.client.post(path + "/handoff", json=review_body(draft)).status_code == 403


def test_review_requires_doctor_messages_and_rolls_back_all_writes_on_storage_failure(rig, monkeypatch):
    cid, _, path = start(rig, danger=True)
    login(rig)
    rig.client.post(path + "/accept")
    assert rig.client.post(path + "/handoff-draft").status_code == 409
    doctor_message(rig.client, path)
    draft = rig.client.post(path + "/handoff-draft").json()
    before = rig.patient.get(f"/conversations/{cid}").json()
    original = rig.store.put
    def fail(namespace, key, value):
        original(namespace, key, value)
        if namespace == "doctor_notifications" and value["status"] == "RESOLVED":
            raise StorageError("Synthetic failure")
    monkeypatch.setattr(rig.store, "put", fail)
    assert rig.client.post(path + "/handoff", json=review_body(draft, "CLEAR_DANGER")).status_code == 503
    assert rig.patient.get(f"/conversations/{cid}").json() == before
    assert rig.client.get("/doctor/notifications?status=ACCEPTED").json()["total"] == 1
    monkeypatch.setattr(rig.store, "put", original)
    assert rig.client.post(path + "/handoff", json=review_body(draft, "CLEAR_DANGER")).status_code == 200


def test_notification_pagination_and_two_doctors_cannot_take_over_the_same_case(rig):
    danger_id, danger_case, _ = start(rig, danger=True)
    normal_id, _, path = start(rig)
    with rig.store.transaction():
        key = (danger_id, danger_case, "u1")
        older = rig.store.get("doctor_notifications", key)
        older["created_at"] = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        rig.store.put("doctor_notifications", key, older)
        followup = older | {"message_id": "u2", "reason": "USER_REQUEST",
                            "created_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()}
        rig.store.put("doctor_notifications", (danger_id, danger_case, "u2"), followup)
    login(rig)
    queue = rig.client.get("/doctor/notifications?limit=1").json()
    next_page = rig.client.get("/doctor/notifications?offset=1&limit=1").json()
    assert queue["total"] == next_page["total"] == 2
    assert queue["items"][0]["conversation_id"] == normal_id
    assert next_page["items"][0]["conversation_id"] == danger_id
    assert datetime.fromisoformat(next_page["items"][0]["created_at"]) == datetime.fromisoformat(followup["created_at"])
    assert next_page["items"][0]["reason"] == "DANGER"
    other = TestClient(rig.client.app)
    try:
        login(rig, "second", other)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda c: c.post(path + "/accept"), [rig.client, other]))
        assert sorted(r.status_code for r in responses) == [200, 409]
    finally:
        other.close()


def test_health_profile_saved_by_patient_and_available_only_during_doctor_assignment(rig):
    cid, case_id, path = start(rig)
    body = {"name": "Hồ sơ thử nghiệm", "allergies": "Dị ứng tự khai",
            "phone": "0901234567", "birth_date": "1995-01-02"}
    profile_url = "/health-profile"
    assert rig.client.get(profile_url).status_code == 401
    assert rig.patient.get(profile_url).json()["revision"] == 0
    assert rig.patient.put(profile_url, json={**body, "email": "forged@example.com"}).status_code == 422
    assert rig.patient.put(profile_url, json={**body, "birth_date": "2999-01-01"}).status_code == 422
    response = rig.patient.put(profile_url, json=body)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json()["revision"] == 1
    assert rig.patient.get(profile_url).json()["allergies"] == body["allergies"]
    assert rig.patient.put(profile_url, json=body).status_code == 409
    saved = LocalStore(rig.path)
    try:
        assert saved.get("patient_profiles", (rig.accounts["patient"]["id"],))["revision"] == 1
    finally:
        saved.close()
    login(rig)
    doctor_url = path + profile_url
    assert rig.client.get(profile_url).status_code == 403
    assert rig.patient.get(doctor_url).status_code == 403
    assert rig.client.get(doctor_url).status_code == 404
    assert rig.client.post(path + "/accept").status_code == 200
    response = rig.client.get(doctor_url)
    assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
    assert response.json()["profile"]["allergies"] == body["allergies"]
    assert not {"email", "phone", "revision"} & response.json()["profile"].keys()
    other = TestClient(rig.client.app)
    try:
        login(rig, "second", other)
        assert other.get(doctor_url).status_code == 404
    finally:
        other.close()
    public, _ = doctor_message(rig.client, path)
    draft = rig.client.post(path + "/handoff-draft").json()
    review = review_body(draft, "CLOSE_CASE")
    assert rig.client.post(path + "/handoff", json=review).status_code == 200
    assert rig.client.get(doctor_url).status_code == 404
    history = rig.patient.get(profile_url + "/history").json()
    assert history["total_conversations"] == 1
    visit, = history["visits"]
    assert (visit["conversation_id"], visit["case_id"]) == (cid, case_id)
    assert visit["doctor_review"]["excerpt"] == public["content"]
    assert review["content"]["summary"] not in str(visit)


def test_health_history_excludes_conversations_without_current_owner(rig):
    cid, _, _ = start(rig)
    with rig.store.transaction():
        example = rig.store.get("sessions", cid)
        example["conversation"]["conversation_id"] = "legacy_unowned"
        rig.store.put("sessions", "legacy_unowned", example)
        example["conversation"]["conversation_id"] = "foreign_owned"
        rig.store.put("sessions", "foreign_owned", example)
        rig.store.put("conversation_owners", ("foreign_owned",), "another-patient")
    response = rig.patient.get("/health-profile/history?limit=1")
    assert response.status_code == 200
    assert response.json()["total_conversations"] == 1
    assert [visit["conversation_id"] for visit in response.json()["visits"]] == [cid]


def test_session_risk_changes_invalidate_draft_even_without_a_new_message(rig):
    cid, _, path = start(rig)
    login(rig)
    rig.client.post(path + "/accept")
    doctor_message(rig.client, path)
    draft = rig.client.post(path + "/handoff-draft").json()
    with rig.store.transaction():
        session = rig.store.get("sessions", cid)
        session["latest_risk"]["assessment_source"] = "RAG"
        rig.store.put("sessions", cid, session)
    response = rig.client.post(path + "/handoff", json=review_body(draft))
    assert response.status_code == 409 and "refresh" in response.json()["detail"]


def test_new_danger_notifies_the_active_doctor_without_restarting_ai_replies(rig):
    cid, _, path = start(rig)
    login(rig)
    accepted = rig.client.post(path + "/accept").json()
    posted = rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u2", content="Tôi đau đầu và mới khó thở."))
    assert posted.status_code == 200 and posted.json()["output"]["status"] == "NO_REPLY"
    assert posted.json()["output"]["risk_warning"] is None
    assert posted.json()["output"]["response_text"] is None
    case = posted.json()["session"]["conversation"]["clinical_state"]["cases"][0]
    assert case["workflow"]["status"] == "CONSULTING" and case["response_mode"] == "DOCTOR_ACTIVE"
    queue = rig.client.get("/doctor/notifications").json()
    assert queue["total"] == 1 and queue["items"][0]["reason"] == "DANGER"
    assert queue["items"][0]["message_id"] == "u2"
    second = rig.client.post(path + "/accept").json()
    assert sum(m["role"] == "SYSTEM" for m in second["conversation"]["messages"]) == sum(
        m["role"] == "SYSTEM" for m in accepted["conversation"]["messages"])
    assert rig.client.get("/doctor/notifications").json()["total"] == 0


def test_doctor_clears_warning_in_place_and_new_danger_reaches_the_same_doctor(rig, monkeypatch):
    from medical_chatbot.agents.intake import graph
    from medical_chatbot.schemas.outputs import CaseResolution, InputProcessorOutput

    cid, case_id, path = start(rig, danger=True)
    clear = path + "/clear-danger"
    assert rig.patient.post(clear, json={"latest_message_id": "u1"}).status_code == 403
    doctor_id = login(rig)
    assert rig.client.post(clear, json={"latest_message_id": "u1"}).status_code == 409
    accepted = rig.client.post(path + "/accept").json()
    current = accepted["conversation"]["messages"][-1]["message_id"]
    assert rig.client.post(clear, json={"latest_message_id": "u1"}).status_code == 409
    with closing(TestClient(rig.client.app)) as another:
        login(rig, "second", another)
        assert another.post(clear, json={"latest_message_id": current}).status_code == 409
    response = rig.client.post(clear, json={"latest_message_id": current})
    assert response.status_code == 200
    case = response.json()["conversation"]["clinical_state"]["cases"][0]
    assert case["risk_assessment"]["level"] == "NOT_ASSESSED"
    assert case["active_doctor_id"] == doctor_id and case["response_mode"] == "DOCTOR_ACTIVE"
    assert case["danger_clearance"]["doctor_id"] == doctor_id
    assert response.json()["risk_by_case"] == {}
    assert rig.patient.get(f"/conversations/{cid}").json()["conversation"]["clinical_state"]["cases"][0]["danger_clearance"] is None

    monkeypatch.setattr(graph, "process_input", lambda *_args, **_kwargs: InputProcessorOutput(
        case_result=CaseResolution(resolution="NEW_CASE", new_problem="Khó thở")))
    posted = rig.patient.post(f"/conversations/{cid}/messages", json={"message_id": "u2", "content": "Tôi lại khó thở."}).json()
    assert posted["output"]["status"] == "NO_REPLY" and posted["output"]["risk_warning"] is None
    state = posted["session"]["conversation"]["clinical_state"]
    assert [case["case_id"] for case in state["cases"]] == [case_id]
    assert state["cases"][0]["risk_assessment"]["level"] == "DANGEROUS"
    assert posted["session"]["conversation"]["messages"][-1]["case_ids"] == [case_id]
    assert rig.client.get("/doctor/notifications").json()["items"][0]["message_id"] == "u2"


def test_doctor_brief_and_both_summary_views_render_readable_notes(rig):
    cid, _, path = start(rig)
    assert rig.patient.put("/health-profile", json={"name": "Người bệnh thử nghiệm", "phone": "0901234567"}).status_code == 200
    with rig.store.transaction():
        session = rig.store.get("sessions", cid)
        state = session["conversation"]["clinical_state"]
        state["patient_info"]["age"] = 31
        state["cases"][0]["clinical_data"]["vitals"] = {"temperature": {"value": 38, "unit": "°C"}}
        rig.store.put("sessions", cid, session)
    login(rig)
    brief = {"name": "Người bệnh thử nghiệm", "age": 31}
    assert rig.client.get("/doctor/notifications").json()["items"][0]["patient"] == brief
    overview = rig.client.get(path + "/summary").json()
    assert overview["patient"] == brief
    assert "Nhiệt độ: 38 °C." in overview["summary"] and "clinical_data.vitals" not in overview["summary"]
    assert rig.client.post(path + "/accept").status_code == 200
    doctor_message(rig.client, path)
    draft = rig.client.post(path + "/handoff-draft").json()
    legacy = ('Triệu chứng chính: đau bụng. Vị trí: bụng. Nhiệt độ: Người bệnh cho biết không có. '
              'Bác sĩ (tin doctor_63d6d2b4-1fcb-4c96-80f2-b78e797651bc, 2026-12-13T12:00:26.984292+00:00): '
              'Đã trao đổi với người bệnh. '
              'clinical_data.vitals: {"temperature": {"value": 38, "unit": "°C"}}. duration: một ngày.')
    body = review_body(draft)
    body["content"]["summary"] = legacy
    assert rig.client.post(path + "/handoff", json=body).status_code == 200
    rendered = rig.client.get(f"/doctor/conversations/{cid}").json()["conversation"]["clinical_state"]["cases"][0]["doctor_handoff"]
    assert "Nhiệt độ: 38 °C" in rendered["summary"] and "Thời gian kéo dài: một ngày" in rendered["summary"]
    assert ("Triệu chứng chính: đau bụng.\nVị trí: bụng.\nNhiệt độ: Chưa ghi nhận số đo.\n"
            "Ghi nhận của bác sĩ lúc 19:00 ngày 13/12/2026: Đã trao đổi với người bệnh.") in rendered["summary"]
    assert "doctor_63d6d2b4" not in rendered["summary"] and "+00:00" not in rendered["summary"]
    summary = rig.client.get(path + "/summary").json()
    assert "Ghi nhận của bác sĩ lúc" in summary["summary"]
    assert "lần bàn giao trước" not in summary["summary"] and "Đã trao đổi với người bệnh." not in summary["summary"]
    with rig.store.transaction():
        saved = rig.store.get("sessions", cid)["conversation"]["clinical_state"]["cases"][0]["doctor_handoff"]
    assert saved["summary"] == legacy


def test_clearing_one_case_does_not_clear_other_cases_or_unbound_danger(rig):
    from medical_chatbot.schemas.clinical_state import ClinicalCase
    from medical_chatbot.schemas.risk import RiskResult
    cid, case_id, path = start(rig, danger=True)
    login(rig)
    rig.client.post(path + "/accept")
    doctor_message(rig.client, path)
    with rig.store.transaction():
        session = rig.store.get("sessions", cid)
        session["conversation"]["clinical_state"]["cases"].append(ClinicalCase(
            case_id="another_case", chief_complaint="Triệu chứng khác",
            risk_assessment=dict(level="DANGEROUS", danger_signs=["Synthetic signal"])).model_dump(mode="json"))
        at = session["conversation"]["messages"][-1]["timestamp"]
        for mid, cases in (("unbound_message", []), ("other_message", ["another_case"])):
            session["conversation"]["messages"].append(dict(message_id=mid, role="USER", content="Synthetic raw input",
                                                            timestamp=at, case_ids=cases))
        unrelated = RiskResult(assessment_source="RAG", assessment_status="ASSESSED", result="DANGEROUS",
            reason="Synthetic unbound signal", signals=[dict(description="Synthetic unresolved signal",
                source=dict(message_id="unbound_message", source_text="Synthetic raw input"))]).model_dump(mode="json")
        other_risk = json.loads(json.dumps(unrelated))
        other_risk["signals"][0]["source"]["message_id"] = "other_message"
        session["unbound_risk"] = unrelated
        session["risk_by_case"]["another_case"] = other_risk
        rig.store.put("sessions", cid, session)
    draft = rig.client.post(path + "/handoff-draft").json()
    result = rig.client.post(path + "/handoff", json=review_body(draft, "CLEAR_DANGER"))
    assert result.status_code == 200
    assert case_id not in result.json()["risk_by_case"]
    assert "another_case" not in result.json()["risk_by_case"]
    assert result.json()["unbound_risk"] is None
    assert "other_message" not in result.text
    assert "other_message" not in str(draft) and "unbound_message" not in str(draft)
    with rig.store.transaction():
        persisted = rig.store.get("sessions", cid)
    assert persisted["risk_by_case"]["another_case"] == other_risk
    assert persisted["unbound_risk"] == unrelated
    assert persisted["latest_risk"]["result"] == "DANGEROUS"


def test_doctor_summary_during_takeover_keeps_consulting_mode(rig):
    cid, _, path = start(rig)
    login(rig)
    rig.client.post(path + "/accept")
    doctor_message(rig.client, path)
    before = rig.patient.get(f"/conversations/{cid}").json()
    result = rig.patient.post(f"/conversations/{cid}/consultation")
    assert result.status_code == 200 and result.json()["purpose"] == "DOCTOR_SUMMARY"
    assert result.json()["status"] == "HANDOFF_DOCTOR" and result.json()["draft_response"] is None
    private = rig.client.get(path + "/summary")
    assert private.status_code == 200 and private.json()["confirmed_findings"]
    assert private.json()["summary"] not in result.text
    after = rig.patient.get(f"/conversations/{cid}").json()
    assert after["conversation"]["messages"] == before["conversation"]["messages"]
    case = after["conversation"]["clinical_state"]["cases"][0]
    assert case["response_mode"] == "DOCTOR_ACTIVE" and case["workflow"]["status"] == "CONSULTING"


def test_new_emergency_after_doctor_review_creates_a_new_notification(rig):
    client = rig.client
    cid = rig.patient.post("/conversations", json=dict(patient_id="synthetic_escalation")).json()["conversation"]["conversation_id"]
    first = rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u1", content="Tôi đau đầu và choáng.")).json()
    assert first["output"]["risk"]["result"] == "DANGEROUS" and not first["output"]["risk"]["emergency"]
    case_id = first["session"]["conversation"]["clinical_state"]["current_case_id"]
    path = f"/doctor/conversations/{cid}/cases/{case_id}"
    login(rig)
    client.post(path + "/accept")
    doctor_message(client, path)
    draft = client.post(path + "/handoff-draft").json()
    assert client.post(path + "/handoff", json=review_body(draft)).status_code == 200
    assert client.get("/doctor/notifications").json()["total"] == 0
    escalated = rig.patient.post(f"/conversations/{cid}/messages", json=dict(message_id="u2", content="Tôi đau đầu và mới khó thở.")).json()
    assert escalated["output"]["risk"]["emergency"] and DANGER_WARNING in escalated["output"]["response_text"]
    queue = client.get("/doctor/notifications").json()
    assert queue["total"] == 1 and queue["items"][0]["message_id"] == "u2"
    assert queue["items"][0]["reason"] == "DANGER"


def test_clear_danger_does_not_invalidate_another_cases_current_screening(rig):
    from medical_chatbot.schemas.clinical_state import ClinicalCase
    from medical_chatbot.schemas.risk import RiskResult
    cid, _, path = start(rig, danger=True)
    login(rig)
    rig.client.post(path + "/accept")
    doctor_message(rig.client, path)
    screening = RiskResult(assessment_source="LLM_SCREENING", assessment_status="ASSESSED", result="SAFE",
                           reason="Synthetic screening for the other current case").model_dump(mode="json")
    with rig.store.transaction():
        session = rig.store.get("sessions", cid)
        state = session["conversation"]["clinical_state"]
        state["cases"].append(ClinicalCase(case_id="other_current", chief_complaint="Triệu chứng khác").model_dump(mode="json"))
        state["current_case_id"] = "other_current"
        session["latest_risk"] = screening
        rig.store.put("sessions", cid, session)
    draft = rig.client.post(path + "/handoff-draft").json()
    response = rig.client.post(path + "/handoff", json=review_body(draft, "CLEAR_DANGER"))
    assert response.status_code == 200
    assert len(response.json()["conversation"]["clinical_state"]["cases"]) == 1
    assert response.json()["latest_risk"] is None
    with rig.store.transaction():
        persisted = rig.store.get("sessions", cid)
    assert persisted["conversation"]["clinical_state"]["current_case_id"] == "other_current"
    assert persisted["latest_risk"] == screening


def test_doctor_access_is_scoped_to_queue_and_assigned_cases(rig):
    from medical_chatbot.schemas.clinical_state import ClinicalCase

    cid, case_id, case_path = start(rig)
    login(rig)
    client = rig.client
    view = f"/doctor/conversations/{cid}"
    assert client.get(view, params={"case_id": case_id}).status_code == 404
    assert client.get(case_path + "/summary").status_code == 200
    with rig.store.transaction():
        session = rig.store.get("sessions", cid)
        state = session["conversation"]["clinical_state"]
        state["cases"].append(ClinicalCase(case_id="separate_case").model_dump(mode="json"))
        session["conversation"]["messages"].append({
            "message_id": "separate_message", "content": "Unrelated case material", "role": "USER",
            "timestamp": session["conversation"]["messages"][-1]["timestamp"], "case_ids": ["separate_case"],
        })
        rig.store.put("sessions", cid, session)
    assert client.post(view + "/cases/separate_case/accept").status_code == 404
    accepted = client.post(case_path + "/accept")
    assert accepted.status_code == 200 and "separate_message" not in accepted.text
    assert client.get(view, params={"case_id": "separate_case"}).status_code == 404
    doctor_message(client, case_path)
    other = TestClient(rig.client.app)
    try:
        login(rig, "second", other)
        assert other.get(view, params={"case_id": case_id}).status_code == 404
        assert other.post(case_path + "/accept").status_code == 409
        assert other.get("/doctor/notifications?status=ACCEPTED").json()["total"] == 0
        danger_turn = rig.patient.post(f"/conversations/{cid}/messages", json={
            "message_id": "u_danger", "content": "Tôi đau đầu và mới khó thở.",
        })
        assert danger_turn.json()["output"]["status"] == "NO_REPLY"
        assert client.get("/doctor/notifications").json()["items"][0]["reason"] == "DANGER"
        assert other.get("/doctor/notifications").json()["total"] == 0
        draft = client.post(case_path + "/handoff-draft").json()
        assert client.post(case_path + "/handoff", json=review_body(draft)).status_code == 200
        assert client.get(view).status_code == 200
        assert other.get(view).status_code == 404
        assert other.get("/doctor/notifications?status=RESOLVED").json()["total"] == 0
    finally:
        other.close()
