"""Exercise real role checks, publishing commands and appointment lifecycle."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest

from medcare_backend.api import create_app
from medcare_backend.auth import Register, create_account
from medcare_backend.clinic_api import VN
from medcare_backend.seed_clinic import LEGACY_ARTICLES, seed_clinic
from medcare_backend.specialty_topics import TOPICS
from medcare_backend.storage import LocalStore
from tests.api_helpers import login_patient


def test_seed_catalog_preserves_published_content_and_samples_are_not_bookable(tmp_path):
    store = LocalStore(str(tmp_path / "catalog.sqlite"))
    with store.transaction():
        store.put("clinic_catalog", ("published",), {
            "revision": 3,
            "specialties": [
                {"id": "general", "name": "Nội khoa", "description": "Tên đã công bố.", "price": 210000},
                {"id": "cardiology", "name": "Tim mạch", "description": "Thông tin riêng.",
                 "details": {"audience": "Đã biên tập.", "visit_topics": ["Theo dõi định kỳ"]}},
                {"id": "respiratory", "name": "Hô hấp", "description": "Thông tin riêng.", "details": None},
            ],
        })
    assert seed_clinic(store) == {"specialty_details": 2, "specialties": 3, "articles": 18, "sample_doctors": 9}
    assert seed_clinic(store) == {"specialty_details": 0, "specialties": 0, "articles": 0, "sample_doctors": 0}
    with TestClient(create_app(storage=store)) as client:
        catalog = client.get("/clinic/catalog").json()
        specialties = {item["id"]: item for item in catalog["specialties"]}
        assert specialties["general"]["name"] == "Nội khoa"
        assert specialties["general"]["price"] == 210000
        assert specialties["general"]["details"]["source_url"].startswith("https://")
        assert len(specialties["general"]["details"]["topics"]) == 3
        assert specialties["cardiology"]["details"]["audience"] == "Đã biên tập."
        assert specialties["cardiology"]["details"]["preparation"]["items"]
        assert specialties["respiratory"]["details"] is None
        assert all(article["source_url"].startswith("https://") for article in catalog["articles"])
        assert all(sum(block.startswith("## ") for block in article["paragraphs"]) >= 3
                   for article in catalog["articles"])
        assert {category: sum(article["category"] == category for article in catalog["articles"])
                for category in ("Đi khám", "Dinh dưỡng", "Vận động", "Phòng bệnh")} == {
                    "Đi khám": 5, "Dinh dưỡng": 4, "Vận động": 4, "Phòng bệnh": 5,
                }
        assert all(doctor["is_sample"] and not doctor["accepts_booking"] for doctor in catalog["doctors"])
        assert {doctor["specialty"] for doctor in catalog["doctors"]} == set(specialties)
        assert all(doctor["focus_areas"] and doctor["qualifications"] for doctor in catalog["doctors"])
        assert all(len(doctor["training_history"]) == 2 and len(doctor["career_history"]) == 2
                   and doctor["visit_process"] and doctor["visit_preparation"] for doctor in catalog["doctors"])
        query = {"specialty": "general", "date": (datetime.now(VN).date() + timedelta(days=1)).isoformat()}
        assert client.get("/appointments/availability", params=query).json() == {"times": []}
        assert client.get("/appointments/availability", params=query | {"doctor": "mau-an"}).status_code == 404


def test_health_guides_upgrade_only_unedited_starter_articles():
    store = LocalStore(":memory:")
    articles = [article.model_dump(mode="json") for article in LEGACY_ARTICLES]
    articles[1]["excerpt"] = "Nội dung do phòng khám biên tập."
    with store.transaction():
        store.put("clinic_catalog", ("published",), {"articles": articles})
    assert seed_clinic(store)["articles"] == 17
    assert seed_clinic(store)["articles"] == 0
    published = {article["id"]: article for article in store.get("clinic_catalog", ("published",))["articles"]}
    assert published[articles[1]["id"]] == articles[1]
    assert published[articles[0]["id"]]["paragraphs"] != articles[0]["paragraphs"]


def test_seed_upgrades_legacy_topic_without_overwriting_editorial_content():
    store = LocalStore(":memory:")
    seed_clinic(store)
    with store.transaction():
        catalog = store.get("clinic_catalog", ("published",))
        general = next(item for item in catalog["specialties"] if item["id"] == "general")
        legacy, edited, hidden = general["details"]["topics"]
        legacy.pop("assessment")
        edited.pop("assessment")
        edited["summary"] = "Hướng dẫn riêng của phòng khám."
        hidden["assessment"] = []
        store.put("clinic_catalog", ("published",), catalog)

    assert seed_clinic(store)["specialty_details"] == 1
    assert seed_clinic(store)["specialty_details"] == 0
    with TestClient(create_app(storage=store)) as client:
        specialties = {item["id"]: item for item in client.get("/clinic/catalog").json()["specialties"]}
        legacy, edited, hidden = specialties["general"]["details"]["topics"]
        assert legacy["assessment"] == TOPICS["general"][0].assessment
        assert edited["summary"] == "Hướng dẫn riêng của phòng khám."
        assert edited.get("assessment") is None
        assert hidden["assessment"] == []
        assert all(topic["assessment"] for key in TOPICS if key != "general"
                   for topic in specialties[key]["details"]["topics"])


def test_demo_booking_is_labeled_and_stops_when_real_slots_are_published():
    store = LocalStore(":memory:")
    assert seed_clinic(store, demo_booking=True)["demo_schedule"] == 1
    assert seed_clinic(store, demo_booking=True)["demo_schedule"] == 0
    password = "SyntheticClinic123!"
    with store.transaction():
        for role in ("ADMIN", "DOCTOR"):
            create_account(store, Register(name=role, email=f"{role.lower()}@clinic.invalid",
                                           password=password), role)
    with TestClient(create_app(storage=store)) as client, closing(TestClient(client.app)) as admin:
        login_patient(client, "demo-booking@clinic.invalid")
        assert admin.post("/auth/login", json={"email": "admin@clinic.invalid", "password": password}).status_code == 200
        today = datetime.now(VN).date()
        day = today + timedelta(days=(1 - today.weekday()) % 7 or 7)
        availability = "/appointments/availability"
        slots = {"specialty": "general", "date": day.isoformat()}
        assert "08:30" in client.get(availability, params=slots).json()["times"]
        body = slots | {"request_id": "demo", "time": "08:30", "name": "Ignored", "phone": "0901234567"}
        assert client.post("/appointments", json=body).status_code == 409
        response = client.post("/appointments", json=body | {"demo": True})
        assert response.status_code == 201
        booking = response.json()
        assert booking["is_demo"] and booking["name"] != body["name"]
        assert "08:30" not in client.get(availability, params=slots).json()["times"]
        assert admin.post(f"/appointments/{booking['id']}/confirm").json()["status"] == "CONFIRMED"

        catalog = admin.get("/admin/clinic").json()
        catalog["doctors"] = [{"email": "doctor@clinic.invalid", "specialty": "general", "title": "Nội khoa",
                               "days": [day.weekday()], "times": ["08:30"]}]
        assert admin.put("/admin/clinic", json=catalog).status_code == 200
        assert client.get(availability, params=slots | {"doctor": "mau-an"}).status_code == 404
        assert client.post("/appointments", json=body | {"demo": True, "request_id": "demo2"}).status_code == 409
        actual = client.post("/appointments", json=body | {"request_id": "official"})
        assert actual.status_code == 201 and not actual.json().get("is_demo")
        assert client.post(f"/appointments/{booking['id']}/cancel").json()["status"] == "CANCELLED"
        assert client.get(availability, params=slots).json()["times"] == []


@pytest.fixture(scope="module")
def clinic(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("clinic") / "clinic.sqlite")
    store = LocalStore(path)
    doctors = {}
    password = "SyntheticClinic123!"
    with store.transaction():
        for role, names in (("DOCTOR", ("doctor", "other")), ("ADMIN", ("admin",))):
            for name in names:
                account = create_account(store, Register(name=name, email=f"{name}@clinic.invalid", password=password), role)
                doctors[name] = account.id
    with ExitStack() as stack:
        root = stack.enter_context(TestClient(create_app(storage=store)))
        clients = {name: stack.enter_context(closing(TestClient(root.app))) for name in
                   ("patient", "second", "doctor", "other", "admin")}
        for name in ("patient", "second"):
            login_patient(clients[name], f"{name}@clinic.invalid")
        for name in ("doctor", "other", "admin"):
            assert clients[name].post("/auth/login", json={"email": f"{name}@clinic.invalid",
                                                           "password": password}).status_code == 200
        yield root, clients, doctors, path


def test_clinic_catalog_booking_and_owned_conversations(clinic):
    guest, users, doctor_ids, path = clinic
    patient, second, doctor, other, admin = (users[key] for key in ("patient", "second", "doctor", "other", "admin"))
    day = datetime.now(VN).date() + timedelta(days=2)
    payload = {
        "specialties": [{"id": "general", "name": "Nội tổng quát", "description": "Thông tin thử nghiệm", "price": 250000}],
        "doctors": [{"email": "doctor@clinic.invalid", "specialty": "general", "title": "Nội tổng quát",
                     "days": [day.weekday()], "times": ["09:00"],
                     "focus_areas": ["Khám ban đầu"], "qualifications": ["Đào tạo Nội khoa"]}],
        "articles": [{"id": "test-article", "title": "Bài kiểm tra", "category": "Hướng dẫn",
                      "excerpt": "Tóm tắt", "paragraphs": ["Nội dung thử nghiệm"]}],
    }
    assert guest.get("/clinic/catalog").json() == {"specialties": [], "doctors": [], "articles": []}
    assert patient.put("/admin/clinic", json=payload).status_code == 403
    invalid = payload | {"doctors": [payload["doctors"][0] | {"email": "patient@clinic.invalid"}]}
    assert admin.put("/admin/clinic", json=invalid).status_code == 422
    assert admin.put("/admin/clinic", json=payload).json()["revision"] == 1
    assert admin.put("/admin/clinic", json=payload).status_code == 409
    catalog = guest.get("/clinic/catalog").json()
    assert catalog["doctors"][0]["id"] == doctor_ids["doctor"]
    assert catalog["doctors"][0]["focus_areas"] == ["Khám ban đầu"]
    assert catalog["doctors"][0]["qualifications"] == ["Đào tạo Nội khoa"]
    assert "email" not in catalog["doctors"][0] and "times" not in catalog["doctors"][0]
    assert catalog["articles"] == payload["articles"]

    body = {"request_id": "first", "specialty": "general", "date": day.isoformat(), "time": "09:00",
            "name": "Người dùng thử", "phone": "0901234567", "reason": "Dữ liệu tổng hợp"}
    availability = "/appointments/availability"
    params = {"date": body["date"], "specialty": "general"}
    assert guest.get(availability, params=params).json() == {"times": ["09:00"]}
    assert guest.post("/appointments", json=body).status_code == 401
    assert patient.post("/appointments", json=body | {"time": "09:30"}).status_code == 409
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda client: client.post("/appointments", json=body), (patient, second)))
    assert sorted(result.status_code for result in responses) == [201, 409]
    winner, loser = (patient, second) if responses[0].status_code == 201 else (second, patient)
    booked = next(result.json() for result in responses if result.status_code == 201)
    assert winner.post("/appointments", json=body).json()["id"] == booked["id"]
    assert winner.post("/appointments", json=body | {"reason": "Đã đổi"}).status_code == 409
    base = f"/appointments/{booked['id']}"
    assert guest.get(availability, params=params).json() == {"times": []}
    assert loser.post(base + "/cancel").status_code == 404
    assert other.post(base + "/confirm").status_code == 404
    assert winner.post(base + "/confirm").status_code == 403
    assert doctor.get("/appointments").json()["items"][0]["id"] == booked["id"]
    assert other.get("/appointments").json()["total"] == 0
    assert doctor.post(base + "/confirm").json()["status"] == "CONFIRMED"
    assert admin.get("/appointments?status=CONFIRMED").json()["total"] == 1
    with TestClient(create_app(database_path=path)) as restarted:
        login_patient(restarted, ("patient" if winner is patient else "second") + "@clinic.invalid")
        assert restarted.get("/appointments").json()["items"][0]["status"] == "CONFIRMED"
    assert winner.post(base + "/cancel").json()["status"] == "CANCELLED"
    assert guest.get(availability, params=params).json() == {"times": ["09:00"]}
    assert loser.post("/appointments", json=body).status_code == 201

    first = patient.post("/conversations").json()["conversation"]["conversation_id"]
    second.post("/conversations")
    assert patient.get("/conversations").json() == {"items": [{"id": first, "title": "Hội thoại mới"}], "total": 1}
    assert doctor.get("/conversations").status_code == 403


def test_schedule_overrides_and_atomic_reschedule(clinic):
    guest, users, doctor_ids, path = clinic
    admin, patient, second = (users[key] for key in ("admin", "patient", "second"))
    today = datetime.now(VN).date()
    day = (today + timedelta(days=8)).isoformat()
    closed = (today + timedelta(days=9)).isoformat()
    catalog = admin.get("/admin/clinic").json()
    if not catalog["doctors"]:
        catalog["specialties"] = [{"id": "general", "name": "Nội tổng quát", "description": "Thử nghiệm"}]
        catalog["doctors"] = [{"email": "doctor@clinic.invalid", "specialty": "general", "title": "Nội khoa",
                               "days": [], "times": []}]
    catalog["doctors"][0]["date_overrides"] = {day: ["08:00", "10:00"], closed: []}
    assert admin.put("/admin/clinic", json=catalog).status_code == 200
    params = {"date": day, "specialty": "general", "doctor": doctor_ids["doctor"]}
    availability = "/appointments/availability"
    assert guest.get(availability, params=params).json() == {"times": ["08:00", "10:00"]}
    assert guest.get(availability, params=params | {"date": closed}).json() == {"times": []}

    payload = params | {"request_id": "move-first", "time": "08:00", "name": "Thử nghiệm", "phone": "0901234567"}
    old = patient.post("/appointments", json=payload).json()
    assert old["confirmation_deadline"] and len(old["code"]) == 10
    other = second.post("/appointments", json=payload | {"request_id": "other-hour", "time": "10:00"}).json()
    url = f"/appointments/{old['id']}/reschedule"
    move = {"date": day, "time": "10:00", "previous_date": day, "previous_time": "08:00"}
    assert patient.post(url, json=move).status_code == 409
    assert guest.get(availability, params=params).json() == {"times": []}

    assert second.post(f"/appointments/{other['id']}/cancel", json={}).status_code == 200
    assert admin.post(f"/appointments/{old['id']}/confirm", json={}).status_code == 200
    moved = patient.post(url, json=move).json()
    assert moved["id"] == old["id"] and moved["status"] == "PENDING" and moved["time"] == "10:00"
    assert patient.post(url, json=move).json()["id"] == old["id"]
    assert guest.get(availability, params=params).json() == {"times": ["08:00"]}
    catalog = admin.get("/admin/clinic").json()
    catalog["doctors"][0]["date_overrides"][day] = []
    assert admin.put("/admin/clinic", json=catalog).status_code == 409

    with closing(LocalStore(path)) as storage, storage.transaction():
        item = storage.get("appointments", (old["id"],))
        item["confirmation_deadline"] = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
        storage.put("appointments", (old["id"],), item)
    assert guest.get(availability, params=params).json() == {"times": ["08:00", "10:00"]}
    expired = patient.get("/appointments", params={"status": "EXPIRED"}).json()["items"]
    assert any(item["id"] == old["id"] for item in expired)
    assert admin.post(f"/appointments/{old['id']}/confirm", json={}).status_code == 409


def test_research_routes_validate_role_and_dataset_shape(clinic, monkeypatch):
    from medcare_backend import research_api

    guest, users, _, _ = clinic
    route = "/research/models/t2d/single"
    monkeypatch.setattr(research_api, "_run_model", lambda *args: {"features": ["A"]} if len(args) == 2 else {"score": 0.25})
    assert guest.get(route).status_code == 401
    assert users["patient"].get(route).status_code == 403
    assert users["admin"].get(route).json() == {"features": ["A"]}
    assert users["admin"].post(route, json={"features": {}}).status_code == 422
    assert users["admin"].post(route, json={"features": {"A": 2}}).json() == {"score": 0.25}
