import time
from contextlib import closing

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from medical_chatbot.api import create_app

from medical_chatbot.auth import COOKIE, Register, build_auth_router, create_account
from medical_chatbot.storage import LocalStore


@pytest.fixture
def auth_client(monkeypatch):
    monkeypatch.setenv("MEDCARE_COOKIE_SECURE", "false")
    store = LocalStore(":memory:")
    app = FastAPI()
    app.include_router(build_auth_router(store))
    with TestClient(app) as client:
        yield client, store
    store.close()


def credentials(**changes):
    return {"email": "test@example.com", "password": "ExampleOnly123!", **changes}


def register(client, **changes):
    return client.post("/auth/register", json={"name": "Nguyễn Văn Test", **credentials(**changes)})


def test_patient_conversation_ownership_covers_all_routes_and_legacy_records(monkeypatch):
    monkeypatch.setenv("MEDCARE_COOKIE_SECURE", "false")
    store = LocalStore(":memory:")
    with TestClient(create_app(storage=store)) as owner, closing(TestClient(owner.app)) as other:
        assert other.post("/conversations").status_code == 401
        patient_id = register(owner).json()["user"]["id"]
        assert register(other, email="other@example.com").status_code == 201
        created = owner.post("/conversations", json={"patient_id": "untrusted-client-value"})
        assert created.status_code == 201
        session = created.json()
        cid = session["conversation"]["conversation_id"]
        assert session["conversation"]["patient_id"] == patient_id
        path = f"/conversations/{cid}"
        guarded = [
            ("GET", path, None), ("GET", path + "/messages", None),
            ("POST", path + "/messages", {"message_id": "u1", "content": "Synthetic"}),
            ("POST", path + "/messages/u1/retry", {"retry_id": "r1"}),
            ("POST", path + "/consultation", None),
        ]
        for method, endpoint, body in guarded:
            assert other.request(method, endpoint, json=body).status_code == 404
        other.post("/auth/logout")
        for method, endpoint, body in guarded:
            assert other.request(method, endpoint, json=body).status_code == 401
        assert owner.get(path).json() == session
        assert owner.get(path + "/messages").json() == []
        # The old client-supplied patient_id is never used to claim a historical session.
        session["conversation"]["conversation_id"] = "legacy"
        with store.transaction():
            store.put("sessions", "legacy", session)
        assert owner.get("/conversations/legacy").status_code == 404


def test_register_hashes_password_and_session_has_httponly_cookie(auth_client):
    client, store = auth_client
    result = register(client, email=" TEST@EXAMPLE.COM ")
    assert result.status_code == 201
    assert set(result.json()["user"]) == {"id", "name", "email", "role"}
    assert result.json()["requires_profile_completion"] is True
    assert result.json()["user"]["email"] == "test@example.com"
    assert "HttpOnly" in result.headers["set-cookie"]
    assert "SameSite=strict" in result.headers["set-cookie"]
    with store.transaction():
        account = store.get("auth_users", ("test@example.com",))
    assert account["password_hash"] != credentials()["password"]
    assert "password" not in account
    assert client.get("/auth/session").json()["user"]["id"] == result.json()["user"]["id"]


def test_patient_profile_completion_persists_across_sign_ins():
    store = LocalStore(":memory:")
    from medcare_backend.api import create_app as create_backend_app

    with TestClient(create_backend_app(storage=store)) as client:
        patient = register(client).json()
        assert patient["requires_profile_completion"] is True
        partial = {"name": patient["user"]["name"], "phone": "0901234567"}
        assert client.put("/health-profile", json=partial).status_code == 200
        assert client.get("/auth/session").json()["requires_profile_completion"] is True
        full = partial | {"sex": "female", "birth_date": "1996-03-15", "revision": 1}
        assert client.put("/health-profile", json=full).status_code == 200
        client.post("/auth/logout")
        assert client.post("/auth/login", json=credentials()).json().get("requires_profile_completion", False) is False
        assert client.get("/auth/session").json().get("requires_profile_completion", False) is False


def test_login_uses_password_and_persisted_role(auth_client):
    client, _ = auth_client
    register(client)
    client.post("/auth/logout")
    assert client.post("/auth/login", json=credentials(password="WrongPassword")).status_code == 401
    assert client.post("/auth/login", json=credentials(role="ADMIN")).status_code == 422
    result = client.post("/auth/login", json=credentials())
    assert result.status_code == 200
    assert result.json()["user"]["role"] == "PATIENT"
    assert client.get("/auth/doctor-access").status_code == 403


@pytest.mark.parametrize("role", ["DOCTOR", "ADMIN"])
def test_public_registration_cannot_choose_privileged_role(auth_client, role):
    client, _ = auth_client
    assert register(client, role=role).status_code == 422
    assert client.get("/auth/session").json() == {"user": None}


@pytest.mark.parametrize("role", ["DOCTOR", "ADMIN"])
def test_shared_login_uses_database_role(auth_client, role):
    client, store = auth_client
    with store.transaction():
        create_account(store, Register(name="Nhân sự MedCare", **credentials()), role)
    result = client.post("/auth/login", json=credentials())
    assert result.status_code == 200
    assert result.json()["user"]["role"] == role
    path = "/auth/admin-access" if role == "ADMIN" else "/auth/doctor-access"
    assert client.get(path).status_code == 200


def test_admin_apis_require_server_authorization(auth_client):
    client, _ = auth_client
    for path in ("/auth/accounts", "/auth/admin-access"):
        assert client.get(path).status_code == 401
    assert client.post("/auth/accounts", json={"name": "Bác sĩ", **credentials()}).status_code == 401
    register(client)
    assert client.get("/auth/accounts").status_code == 403
    assert client.get("/auth/admin-access").status_code == 403
    assert client.post("/auth/accounts", json={"name": "Bác sĩ", **credentials()}).status_code == 403


def test_admin_can_provision_doctor_without_changing_own_session(auth_client):
    client, store = auth_client
    with store.transaction():
        create_account(store, Register(name="Quản trị", **credentials()), "ADMIN")
    client.post("/auth/login", json=credentials())
    doctor = {"name": "Bác sĩ An", **credentials(email="doctor@example.com"), "role": "DOCTOR"}
    result = client.post("/auth/accounts", json=doctor)
    assert result.status_code == 201
    assert result.json()["role"] == "DOCTOR"
    assert set(result.json()) == {"id", "name", "email", "role"}
    assert client.get("/auth/session").json()["user"]["role"] == "ADMIN"
    assert client.post("/auth/accounts", json=doctor).status_code == 409
    assert client.post("/auth/accounts", json={**doctor, "role": "ADMIN"}).status_code == 422
    result = client.get("/auth/accounts?limit=1").json()
    assert result["total"] == 2 and len(result["items"]) == 1
    assert result["counts"] == {"ADMIN": 1, "DOCTOR": 1}
    assert set(result["items"][0]) == {"id", "name", "email", "role"}
    assert client.get("/auth/accounts?role=DOCTOR").json()["items"][0]["email"] == doctor["email"]
    assert client.get("/auth/accounts?offset=1&limit=1").json()["items"][0]["email"] == credentials()["email"]
    assert client.get("/auth/accounts?limit=101").status_code == 422
    client.post("/auth/logout")
    assert client.get("/auth/accounts").status_code == 401
    assert client.post("/auth/login", json=credentials(email=doctor["email"])).json()["user"]["role"] == "DOCTOR"
    assert client.get("/auth/accounts").status_code == 403


def test_admin_role_is_rechecked_from_database_for_existing_session(auth_client):
    client, store = auth_client
    with store.transaction():
        create_account(store, Register(name="Quản trị", **credentials()), "ADMIN")
    client.post("/auth/login", json=credentials())
    assert client.get("/auth/accounts").status_code == 200
    with store.transaction():
        account = store.get("auth_users", (credentials()["email"],))
        store.put("auth_users", (account["email"],), {**account, "role": "PATIENT"})
    assert client.get("/auth/admin-access").status_code == 403
    assert client.get("/auth/accounts").status_code == 403
    assert client.post("/auth/accounts", json={"name": "Bác sĩ", **credentials()}).status_code == 403


def test_duplicate_email_and_weak_password_are_rejected(auth_client):
    client, _ = auth_client
    assert register(client, password="short").status_code == 422
    assert register(client, email="invalid-email").status_code == 422
    assert register(client).status_code == 201
    assert register(client, email="TEST@example.com").status_code == 409


def test_logout_revokes_cookie_on_server(auth_client):
    client, _ = auth_client
    register(client)
    old_cookie = client.cookies.get(COOKIE)
    assert client.post("/auth/logout").status_code == 204
    client.cookies.set(COOKIE, old_cookie)
    assert client.get("/auth/session").json() == {"user": None}
    assert client.get("/auth/doctor-access").status_code == 401


def test_expired_session_and_forged_cookie_are_rejected(auth_client, monkeypatch):
    client, _ = auth_client
    register(client)
    now = time.time()
    monkeypatch.setattr("medical_chatbot.auth.time.time", lambda: now + 9 * 60 * 60)
    assert client.get("/auth/session").json() == {"user": None}
    client.cookies.set(COOKIE, "forged-doctor-session")
    assert client.get("/auth/doctor-access").status_code == 401


def test_login_failures_are_rate_limited(auth_client):
    client, _ = auth_client
    for _ in range(5):
        assert client.post("/auth/login", json=credentials()).status_code == 401
    assert client.post("/auth/login", json=credentials()).status_code == 429


def test_session_cookie_can_require_https(auth_client, monkeypatch):
    client, _ = auth_client
    monkeypatch.setenv("MEDCARE_COOKIE_SECURE", "true")
    assert "Secure" in register(client).headers["set-cookie"]
