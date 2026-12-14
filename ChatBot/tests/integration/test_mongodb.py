"""Opt-in Atlas tests. Fake clinical providers; real MongoDB transactions and indexes.

Run with MEDCARE_TEST_MONGODB=1. Only unique synthetic conversation IDs are used.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from tests.api_helpers import login_patient

from medical_chatbot.api import create_app
from medical_chatbot.agents.intake.graph import build_intake_graph
from medical_chatbot.graph.state import IntakeSession
from medical_chatbot.schemas.conversation import Conversation
from medical_chatbot.storage import StorageConflict, StorageError
from medical_chatbot.mongo_storage import MongoStore


pytestmark = pytest.mark.skipif(os.getenv("MEDCARE_TEST_MONGODB") != "1", reason="Atlas tests are opt-in")


@pytest.fixture
def atlas():
    pytest.importorskip("pymongo")
    from dotenv import dotenv_values
    from pymongo import MongoClient
    config = dotenv_values(".env")
    uri = os.getenv("MONGODB_URI") or config.get("MONGODB_URI")
    database = os.getenv("MONGODB_DATABASE") or config.get("MONGODB_DATABASE") or "medcare_chatbot"
    if not uri:
        pytest.fail("MONGODB_URI is required for opt-in Atlas tests")
    ids, stores = set(), []

    def factory():
        store = MongoStore(uri, database)
        store.initialize()
        stores.append(store)
        return store

    def new_id():
        cid = "integration_" + uuid4().hex
        ids.add(cid)
        return cid

    yield factory, new_id, ids
    # Remove only synthetic documents registered by this fixture, never collections/databases.
    for store in stores:
        store.close()
    if ids:
        with MongoClient(uri, serverSelectionTimeoutMS=10000) as client:
            for name in ("sessions", "turns", "conversations", "messages", "facts", "message_versions", "fact_versions"):
                client[database][name].delete_many({"conversation_id": {"$in": list(ids)}})


@pytest.fixture
def atlas_patient(atlas):
    from pymongo import MongoClient
    factory, _, _ = atlas
    store = factory()
    email = f"patient_{uuid4().hex}@integration.invalid"
    yield lambda client: login_patient(client, email)
    with MongoClient(store._uri, serverSelectionTimeoutMS=10000) as client:
        db = client[store._name]
        db.auth_users.delete_one({"_id": store._identity("auth_users", [email])})
        db.auth_sessions.delete_many({"namespace": "auth_sessions", "value.email": email})


def payload(cid):
    return IntakeSession(conversation=Conversation(conversation_id=cid, patient_id="synthetic"))


def providers(*, bad_question=False, calls=None):
    def extract(data):
        if calls is not None:
            calls.append("extract")
        cases = data["clinical_state"]["cases"]
        return json.dumps({"case_result": {"resolution": "OLD_CASE", "target_case_id": cases[0]["case_id"]}
                          if cases else {"resolution": "NEW_CASE", "new_problem": "headache"}})

    def screen(data):
        msg = data["new_message"]
        return json.dumps(dict(result="SAFE", reason="Synthetic screen", evidence=[
            dict(message_id=msg["message_id"], source_text=msg["content"])]))

    def question(data):
        return "invalid" if bad_question else json.dumps(dict(question="Synthetic question?",
            scope_ids=[s["id"] for s in data["approved_scopes"]]))

    return build_intake_graph(extract_json=extract, risk_json=screen, question_json=question)


def test_atlas_api_restart_history_and_idempotency(atlas, atlas_patient):
    factory, _, ids = atlas
    calls = []
    first_store = factory()
    with TestClient(create_app(providers(calls=calls), storage=first_store)) as client:
        patient_id = atlas_patient(client)
        assert client.get("/health").json()["storage"] == "mongodb"
        cid = client.post("/conversations", json={"patient_id": "synthetic"}).json()["conversation"]["conversation_id"]
        ids.add(cid)
        url = f"/conversations/{cid}"
        body = dict(message_id="m1", content="headache")
        first = client.post(url + "/messages", json=body)
        assert first.status_code == 200 and first.json()["output"]["next_action"] == "ASK_MORE"
        assert client.post(url + "/messages", json=body).json() == first.json()
        assert len(calls) == 1
        assert client.post(url + "/messages", json=body | dict(content="different")).status_code == 409
        assert client.get(url + "/messages?offset=1&limit=1").json()[0]["role"] == "AI"
        with first_store.transaction():
            rows, total = first_store.list_conversations(0, 10, patient_id=patient_id,
                status="COLLECTING", danger=False, since=None, until=None)
            assert total == 1 and rows[0]["conversation_id"] == cid and rows[0]["message_count"] == 2
            assert first_store.history_page(cid, 1, 1)[1] == 2
        saved = client.get(url).json()
    with TestClient(create_app(providers(calls=calls), storage=factory())) as client:
        atlas_patient(client)
        assert client.get(url).json() == saved
        assert client.post(url + "/messages", json=body).json() == first.json()
        assert len(calls) == 1
        assert len(client.get(url + "/messages").json()) == 2
        assert client.get("/conversations/unknown/messages").status_code == 404


def test_atlas_retry_preserves_old_snapshot_and_cache(atlas, atlas_patient):
    factory, _, ids = atlas
    with TestClient(create_app(providers(bad_question=True), storage=factory())) as client:
        atlas_patient(client)
        cid = client.post("/conversations", json={"patient_id": "synthetic"}).json()["conversation"]["conversation_id"]
        ids.add(cid)
        url = f"/conversations/{cid}/messages"
        response = client.post(url, json=dict(message_id="m1", content="headache"))
        assert response.json()["output"]["status"] == "FAILED"
    store = factory()
    with TestClient(create_app(providers(), storage=store)) as client:
        atlas_patient(client)
        retried = client.post(url + "/m1/retry", json=dict(retry_id="r1"))
        assert retried.status_code == 200
        assert retried.json()["output"]["next_action"] == "ASK_MORE"
        assert len(retried.json()["session"]["conversation"]["messages"]) == 2
        with store.transaction():
            before = store.get("before_turns", (cid, "m1"))
            assert before["conversation"]["messages"] == []
    with TestClient(create_app(providers(), storage=factory())) as client:
        atlas_patient(client)
        assert client.post(url + "/m1/retry", json=dict(retry_id="r1")).json() == retried.json()


def test_atlas_commit_failure_rolls_back_all_documents(atlas, monkeypatch):
    factory, new_id, _ = atlas
    store, cid = factory(), new_id()
    def fail(*args):
        raise StorageError("Synthetic failure after session and history writes")
    monkeypatch.setattr(store, "_project_history", fail)
    with pytest.raises(StorageError):
        with store.transaction():
            store.put("sessions", cid, payload(cid).model_dump(mode="json"))
    with store.transaction():
        assert store.get("sessions", cid) is None
        assert store.history(cid, 0, 50) is None


def test_atlas_concurrent_writers_cannot_overwrite_each_other(atlas):
    factory, new_id, _ = atlas
    first, second, cid = factory(), factory(), new_id()
    with first.transaction():
        first.put("sessions", cid, payload(cid).model_dump(mode="json"))
    barrier = Barrier(2)
    def write(pair):
        store, age = pair
        try:
            with store.transaction():
                current = store.get("sessions", cid)
                current["conversation"]["clinical_state"]["patient_info"]["age"] = age
                barrier.wait(timeout=10)
                store.put("sessions", cid, current)
            return "committed"
        except StorageConflict:
            return "conflict"
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(write, [(first, 30), (second, 40)]))
    assert sorted(results) == ["committed", "conflict"]
    with first.transaction():
        assert first.get("sessions", cid)["conversation"]["clinical_state"]["patient_info"]["age"] in (30, 40)


def test_atlas_snapshot_versions_do_not_duplicate_current_messages(atlas):
    factory, new_id, _ = atlas
    store, cid = factory(), new_id()
    current = payload(cid).model_dump(mode="json")
    msg = dict(message_id="m1", role="USER", content="synthetic", timestamp="2026-11-15T00:00:00Z",
               case_ids=[], asked_requirements=[])
    current["conversation"]["messages"].append(msg)
    with store.transaction():
        store.put("sessions", cid, current)
        store.put("before_turns", (cid, "m2"), current)
    current["conversation"]["messages"][0]["case_ids"] = ["synthetic-case"]
    with store.transaction():
        store.put("sessions", cid, current)
    with store.transaction():
        assert store.history(cid, 0, 50)[0]["case_ids"] == ["synthetic-case"]
        assert store.get("before_turns", (cid, "m2"))["conversation"]["messages"][0]["case_ids"] == []
        assert len(store.history(cid, 0, 50)) == 1


def test_atlas_conflict_clarification_metadata_survives_api_restart(atlas, atlas_patient):
    from tests.unit.test_state_merger import conflict_context
    factory, new_id, _ = atlas
    conversation, _, prior = conflict_context()
    conversation.conversation_id = new_id()
    conversation.patient_id = "synthetic_conflict"
    session = IntakeSession(conversation=conversation, facts=prior.facts, conflicts=prior.conflicts)
    store = factory()
    with store.transaction():
        store.put("sessions", conversation.conversation_id, session.model_dump(mode="json"))
    def extract(data):
        msg = data["new_message"]
        return json.dumps(dict(case_result=dict(resolution="OLD_CASE", target_case_id="c1"),
            conflict_answers=[dict(conflict_id=data["last_question"]["asked_conflicts"][0], action="UNKNOWN",
                source=dict(message_id=msg["message_id"], source_text=msg["content"]))]))
    def screen(data):
        msg = data["new_message"]
        return json.dumps(dict(result="SAFE", reason="Synthetic screening", evidence=[
            dict(message_id=msg["message_id"], source_text=msg["content"])]))
    def question(data):
        return json.dumps(dict(question="Synthetic next intake question?", scope_ids=[s["id"] for s in data["approved_scopes"]]))
    graph = build_intake_graph(extract_json=extract, risk_json=screen, question_json=question)
    url = f"/conversations/{conversation.conversation_id}"
    with TestClient(create_app(graph, storage=store)) as client:
        owner = atlas_patient(client)
        with store.transaction():
            store.put("conversation_owners", (conversation.conversation_id,), owner)
        reply = client.post(url + "/messages", json=dict(message_id="unknown_reply", content="I do not remember."))
        assert reply.status_code == 200 and reply.json()["output"]["status"] == "COMPLETED"
        saved = client.get(url).json()
        history = client.get(url + "/messages?limit=200").json()
        assert history == saved["conversation"]["messages"]
        assert history[-2]["conflict_answers"][0]["action"] == "UNKNOWN"
        assert not history[-1]["asked_conflicts"]
    with TestClient(create_app(graph, storage=factory())) as client:
        atlas_patient(client)
        assert client.get(url).json() == saved
        assert client.get(url + "/messages?limit=200").json() == history
        assert saved["conflicts"][0]["clarification_status"] == "UNKNOWN"
        assert saved["conflicts"][0]["answer_source"]["message_id"] == "unknown_reply"


def test_atlas_doctor_notifications_messages_and_approved_handoff_survive_restart(atlas, atlas_patient):
    from contextlib import closing
    from hashlib import sha256
    from pymongo import MongoClient
    from medical_chatbot.auth import Register, create_account
    from tests.unit.test_doctor_api import workflow, review_body
    factory, new_id, _ = atlas
    store, cid = factory(), new_id()
    email, password = "doctor_" + uuid4().hex + "@integration.invalid", "SyntheticDoctor123!"
    owner = None
    try:
        with store.transaction():
            account = create_account(store, Register(name="Synthetic doctor", email=email, password=password), "DOCTOR")
        calls = []
        with TestClient(create_app(workflow(calls), storage=store)) as client, closing(TestClient(client.app)) as patient:
            owner = atlas_patient(patient)
            with store.transaction():
                session = payload(cid)
                session.conversation.patient_id = owner
                store.put("sessions", cid, session.model_dump(mode="json"))
                store.put("conversation_owners", (cid,), owner)
            profile = patient.put("/health-profile", json={"name": "Synthetic patient", "allergies": "Synthetic data"})
            assert profile.status_code == 200
            response = patient.post(f"/conversations/{cid}/messages",
                json=dict(message_id="u1", content="Tôi bị đau đầu và muốn gặp bác sĩ."))
            assert response.status_code == 200
            case_id = response.json()["session"]["conversation"]["clinical_state"]["current_case_id"]
            path = f"/doctor/conversations/{cid}/cases/{case_id}"
            assert client.post("/auth/login", json=dict(email=email, password=password)).status_code == 200
            queue = client.get(f"/doctor/notifications?conversation_id={cid}").json()
            assert queue["total"] == 1 and queue["items"][0]["reason"] == "USER_REQUEST"
            assert queue["items"][0]["patient"] == {"name": "Synthetic patient", "age": None}
            assert patient.get(path + "/summary").status_code == 403
            assert client.get(path + "/summary").json()["confirmed_findings"]
            assert client.get(path + "/health-profile").status_code == 404
            assert client.post(path + "/accept").status_code == 200
            posted = patient.post(f"/conversations/{cid}/messages",
                json={"message_id": "u2", "content": "Tôi đau đầu và mới khó thở."}).json()
            assert posted["output"]["status"] == "NO_REPLY" and posted["output"]["risk_warning"] is None
            cleared = client.post(path + "/clear-danger", json={"latest_message_id": "u2"})
            assert cleared.status_code == 200
            current = cleared.json()["conversation"]["clinical_state"]["cases"][0]
            assert current["risk_assessment"]["level"] == "NOT_ASSESSED"
            assert current["response_mode"] == "DOCTOR_ACTIVE"
            doctor_profile = client.get(path + "/health-profile").json()
            assert doctor_profile["profile"]["allergies"] == "Synthetic data"
            body = dict(message_id="d1", content="Bác sĩ đã trao đổi và thống nhất kế hoạch theo dõi.")
            message = client.post(path + "/messages", json=body)
            assert message.status_code == 200 and message.json()["doctor_id"] == account.id
            assert client.post(path + "/messages", json=body).json() == message.json()
            draft = client.post(path + "/handoff-draft").json()
            confirmed = client.post(path + "/handoff", json=review_body(draft))
            assert confirmed.status_code == 200
            expected = confirmed.json()
            history = patient.get(f"/conversations/{cid}/messages?limit=200").json()
        with TestClient(create_app(workflow(calls), storage=factory())) as client, closing(TestClient(client.app)) as patient:
            atlas_patient(patient)
            assert client.post("/auth/login", json=dict(email=email, password=password)).status_code == 200
            assert client.get(f"/doctor/conversations/{cid}").json() == expected
            assert patient.get(f"/conversations/{cid}/messages?limit=200").json() == history
            assert patient.get("/health-profile").json()["allergies"] == "Synthetic data"
            timeline = patient.get("/health-profile/history").json()
            assert timeline["total_conversations"] == 1
            assert timeline["visits"][0]["doctor_review"]["excerpt"] == body["content"]
            assert client.get(path + "/health-profile").status_code == 404
            resolved = client.get(f"/doctor/notifications?conversation_id={cid}&status=RESOLVED").json()
            assert resolved["total"] == 2 and all(item["doctor_id"] == account.id for item in resolved["items"])
            assert client.post(path + "/handoff", json=review_body(draft)).status_code == 409
    finally:
        # Delete only this test's unique synthetic account/session/limit records.
        with MongoClient(store._uri, serverSelectionTimeoutMS=10000) as client:
            database = client[store._name]
            database.auth_users.delete_one({"_id": store._identity("auth_users", [email])})
            database.auth_sessions.delete_many({"namespace": "auth_sessions", "value.email": email})
            limit_key = sha256(f"testclient|{email}".encode()).hexdigest()
            database.auth_login_limits.delete_one({"_id": store._identity("auth_login_limits", [limit_key])})
            if owner:
                database.patient_profiles.delete_one({"_id": store._identity("patient_profiles", [owner])})
