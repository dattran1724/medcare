"""Published clinic content and appointment booking for authenticated accounts."""
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import AnyHttpUrl, Field, StringConstraints, model_validator

from medcare_backend.auth import Account, find_account, require_role
from medical_chatbot.schemas.base import NonEmpty, Schema

VN = timezone(timedelta(hours=7))
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
Time = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]
Day = Annotated[int, Field(ge=0, le=6)]
Status = Literal["PENDING", "CONFIRMED", "CANCELLED"]


class VisitPreparation(Schema):
    items: list[Annotated[NonEmpty, Field(max_length=220)]] = Field(min_length=1, max_length=8)
    source_url: AnyHttpUrl | None = None


class SpecialtyTopic(Schema):
    id: Slug
    title: NonEmpty = Field(max_length=100)
    summary: NonEmpty = Field(max_length=300)
    assessment: list[Annotated[NonEmpty, Field(max_length=220)]] | None = Field(default=None, max_length=4)
    questions: list[Annotated[NonEmpty, Field(max_length=180)]] = Field(min_length=1, max_length=5)
    preparation: list[Annotated[NonEmpty, Field(max_length=220)]] = Field(min_length=1, max_length=5)
    source_url: AnyHttpUrl


class SpecialtyDetails(Schema):
    audience: NonEmpty = Field(max_length=350)
    visit_topics: list[Annotated[NonEmpty, Field(max_length=160)]] = Field(min_length=1, max_length=10)
    source_url: AnyHttpUrl | None = None
    preparation: VisitPreparation | None = None
    topics: list[SpecialtyTopic] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def unique_topics(self):
        if len({topic.id for topic in self.topics}) != len(self.topics):
            raise ValueError("Mã nhóm nội dung phải duy nhất trong chuyên khoa.")
        return self


class Specialty(Schema):
    id: Slug
    name: NonEmpty = Field(max_length=100)
    description: NonEmpty = Field(max_length=600)
    price: int | None = Field(default=None, ge=0, le=100000000)
    details: SpecialtyDetails | None = None


class Clinician(Schema):
    email: NonEmpty
    specialty: Slug
    title: NonEmpty = Field(max_length=120)
    description: str = Field(default="", max_length=1600)
    experience: str = Field(default="", max_length=120)
    days: list[Day] = Field(max_length=7)
    times: list[Time] = Field(max_length=24)


class Article(Schema):
    id: Slug
    title: NonEmpty = Field(max_length=160)
    category: NonEmpty = Field(max_length=80)
    excerpt: NonEmpty = Field(max_length=350)
    paragraphs: list[Annotated[NonEmpty, Field(max_length=3000)]] = Field(min_length=1, max_length=15)
    source_url: AnyHttpUrl | None = None


class SampleDoctor(Schema):
    id: Slug
    name: NonEmpty = Field(max_length=100)
    specialty: Slug
    title: NonEmpty = Field(max_length=120)
    description: NonEmpty = Field(max_length=600)
    portrait: Literal["an", "linh", "minh"]


class DemoSchedule(Schema):
    doctor_id: Slug
    days: list[Day] = Field(min_length=1, max_length=7)
    times: list[Time] = Field(min_length=1, max_length=24)


class Catalog(Schema):
    revision: int = Field(default=0, ge=0)
    specialties: list[Specialty] = Field(default_factory=list, max_length=50)
    doctors: list[Clinician] = Field(default_factory=list, max_length=100)
    articles: list[Article] = Field(default_factory=list, max_length=100)
    sample_doctors: list[SampleDoctor] = Field(default_factory=list, max_length=12)
    demo_schedule: DemoSchedule | None = None

    @model_validator(mode="after")
    def references(self):
        keys = {item.id for item in self.specialties}
        if (len(keys) != len(self.specialties) or len({item.id for item in self.articles}) != len(self.articles)
                or len({item.email.lower() for item in self.doctors}) != len(self.doctors)
                or len({item.id for item in self.sample_doctors}) != len(self.sample_doctors)):
            raise ValueError("Duplicate clinic records")
        if any(item.specialty not in keys for item in self.doctors):
            raise ValueError("Doctor specialty must exist")
        return self


class AppointmentRequest(Schema):
    request_id: Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]
    specialty: Slug
    doctor: str | None = Field(default=None, min_length=1, max_length=100)
    date: date
    time: Time
    name: NonEmpty = Field(max_length=100)
    phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^(?:\+84|0)[0-9 ]{8,12}$")]
    reason: str = Field(default="", max_length=1000)
    demo: bool = False


def _catalog(store):
    return Catalog.model_validate(store.get("clinic_catalog", ("published",), {}))


def _doctors(store, catalog):
    for profile in catalog.doctors:
        account = store.get("auth_users", (profile.email.lower(),))
        if account and account["role"] == "DOCTOR":
            yield account, profile


def _demo_doctor(catalog, doctors):
    schedule = catalog.demo_schedule
    if schedule is None or any(profile.days and profile.times for _, profile in doctors):
        return None
    return next((doctor for doctor in catalog.sample_doctors
                 if doctor.id == schedule.doctor_id
                 and any(item.id == doctor.specialty for item in catalog.specialties)), None)


def _window(day, now):
    return now.date() <= day <= now.date() + timedelta(days=30)


def _future(day, slot, now):
    return datetime.combine(day, time.fromisoformat(slot), VN) > now


def _candidates(store, catalog, specialty, doctor_id):
    if not any(item.id == specialty for item in catalog.specialties):
        raise HTTPException(404, "Chuyên khoa chưa mở đặt lịch.")
    doctors = list(_doctors(store, catalog))
    candidates = [(account, profile) for account, profile in doctors
                  if profile.days and profile.times and profile.specialty == specialty
                  and (doctor_id is None or account["id"] == doctor_id)]
    sample = _demo_doctor(catalog, doctors)
    if sample and sample.specialty == specialty and (doctor_id is None or sample.id == doctor_id):
        candidates.append(({"id": sample.id, "name": sample.name, "is_demo": True}, catalog.demo_schedule))
    if doctor_id and not candidates:
        raise HTTPException(404, "Bác sĩ không có lịch cho chuyên khoa này.")
    return candidates


def _open_times(candidates, day, now, occupied):
    for account, profile in candidates:
        if day.weekday() in profile.days:
            yield account, [time for time in sorted(set(profile.times))
                            if _future(day, time, now) and (account["id"], time) not in occupied]


def _audience(store, request):
    account = find_account(store, request)
    if account is None:
        raise HTTPException(401, "Vui lòng đăng nhập.")
    return Account.model_validate({key: account[key] for key in Account.model_fields})


def build_clinic_router(store):
    router = APIRouter(tags=["Clinic"])

    @router.get("/clinic/catalog")
    def catalog():
        with store.transaction():
            content = _catalog(store)
            real = list(_doctors(store, content))
            doctors = [{"id": account["id"], "name": account["name"], "specialty": profile.specialty,
                        "title": profile.title, "description": profile.description, "experience": profile.experience,
                        "accepts_booking": bool(profile.days and profile.times)}
                       for account, profile in real]
            demo = _demo_doctor(content, real)
            specialty_ids = {item.id for item in content.specialties}
            samples = content.sample_doctors if not doctors else [demo] if demo else []
            doctors.extend(profile.model_dump() | {
                "is_sample": True, "accepts_booking": profile == demo,
                "is_demo_booking": profile == demo, "experience": "",
                "demo_days": content.demo_schedule.days if profile == demo else [],
            } for profile in samples if profile.specialty in specialty_ids)
            return {"specialties": content.specialties,
                    "articles": [article.model_dump(mode="json", exclude_none=True) for article in content.articles],
                    "doctors": doctors}

    @router.get("/admin/clinic")
    def edit_catalog(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            require_role(store, request, "ADMIN")
            return _catalog(store)

    @router.put("/admin/clinic")
    def publish(body: Catalog, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            require_role(store, request, "ADMIN")
            current = _catalog(store)
            if body.revision != current.revision:
                raise HTTPException(409, "Danh mục đã thay đổi. Tải lại trước khi lưu.")
            if len(list(_doctors(store, body))) != len(body.doctors):
                raise HTTPException(422, "Mỗi hồ sơ bác sĩ cần email của một tài khoản bác sĩ.")
            previous_details = {item.id: item.details for item in current.specialties}
            for item in body.specialties:
                previous = previous_details.get(item.id)
                if "details" not in item.model_fields_set:
                    item.details = previous
                elif previous and item.details:
                    for field in ("preparation", "topics"):
                        if field not in item.details.model_fields_set:
                            setattr(item.details, field, getattr(previous, field))
            if "demo_schedule" not in body.model_fields_set:
                body.demo_schedule = current.demo_schedule
            body.revision += 1
            store.put("clinic_catalog", ("published",), body.model_dump(mode="json"))
            return body

    @router.get("/appointments/availability")
    def availability(date: date, specialty: Slug, response: Response, doctor: str | None = None):
        response.headers["Cache-Control"] = "no-store"
        now = datetime.now(VN)
        if not _window(date, now):
            raise HTTPException(422, "Chọn ngày trong 30 ngày tới.")
        with store.transaction():
            candidates = _candidates(store, _catalog(store), specialty, doctor)
            booked = store.occupied_slots(date.isoformat())
            return {"times": sorted({time for _, times in _open_times(candidates, date, now, booked)
                                     for time in times})}

    @router.post("/appointments", status_code=201)
    def book(body: AppointmentRequest, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            patient = require_role(store, request, "PATIENT")
            key = (patient.id, body.request_id)
            payload = body.model_dump(mode="json", exclude={"demo"})
            if body.demo:
                payload.update(demo=True, name="Người khám thử nghiệm", phone="0900000000", reason="")
            fingerprint = sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
            old = store.get("appointment_requests", key)
            if old:
                if old["fingerprint"] != fingerprint:
                    raise HTTPException(409, "Yêu cầu đã được sử dụng với thông tin khác.")
                return store.get("appointments", (old["id"],))
            now = datetime.now(VN)
            if not _window(body.date, now) or not _future(body.date, body.time, now):
                raise HTTPException(422, "Chọn khung giờ chưa qua trong 30 ngày tới.")
            content = _catalog(store)
            candidates = _candidates(store, content, body.specialty, body.doctor)
            day = body.date.isoformat()
            patient_slot = (_slot_kind("patient", body.demo), patient.id, day, body.time)
            if store.get("appointment_slots", patient_slot):
                raise HTTPException(409, "Bạn đã có lịch trong khung giờ này.")
            for account, times in _open_times(candidates, body.date, now, set()):
                if bool(account.get("is_demo")) != body.demo:
                    continue
                doctor_slot = (_slot_kind("doctor", body.demo), account["id"], day, body.time)
                if body.time not in times or store.get("appointment_slots", doctor_slot):
                    continue
                item = {key: payload[key] for key in ("date", "time", "name", "phone", "reason", "specialty")}
                item.update(id=uuid4().hex, patient_id=patient.id, doctor_id=account["id"], doctor_name=account["name"],
                            specialty_name=next(s.name for s in content.specialties if s.id == body.specialty),
                            status="PENDING", created_at=datetime.now(timezone.utc).isoformat())
                if body.demo:
                    item["is_demo"] = True
                store.put("appointments", (item["id"],), item)
                store.put("appointment_slots", doctor_slot, item["id"])
                store.put("appointment_slots", patient_slot, item["id"])
                store.put("appointment_requests", key, {"id": item["id"], "fingerprint": fingerprint})
                return item
            raise HTTPException(409, "Khung giờ đã hết. Hãy chọn giờ khác.")

    @router.get("/appointments")
    def appointments(request: Request, response: Response, status: Status | None = None,
                     offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            account = _audience(store, request)
            field = {"PATIENT": "patient_id", "DOCTOR": "doctor_id"}.get(account.role)
            items, total = store.list_appointments(offset, limit, status=status, field=field, owner=account.id)
            return {"items": items, "total": total}

    @router.post("/appointments/{appointment_id}/{action}")
    def change_appointment(appointment_id: str, action: Literal["confirm", "cancel"], request: Request,
                           response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            account = _audience(store, request)
            key = (appointment_id,)
            item = store.get("appointments", key)
            field = {"PATIENT": "patient_id", "DOCTOR": "doctor_id"}.get(account.role)
            if not item or (field and item[field] != account.id):
                raise HTTPException(404, "Không tìm thấy lịch hẹn.")
            if action == "confirm" and account.role == "PATIENT":
                raise HTTPException(403, "Chỉ bác sĩ hoặc quản trị viên được xác nhận lịch hẹn.")
            target = "CONFIRMED" if action == "confirm" else "CANCELLED"
            if item["status"] == target:
                return item
            if item["status"] == "CANCELLED" or not _future(date.fromisoformat(item["date"]), item["time"], datetime.now(VN)):
                raise HTTPException(409, "Lịch đã hủy hoặc đã qua giờ hẹn.")
            item.update(status=target, updated_by=account.id, updated_at=datetime.now(timezone.utc).isoformat())
            if target == "CANCELLED":
                for kind in ("doctor", "patient"):
                    slot = (_slot_kind(kind, item.get("is_demo")), item[f"{kind}_id"], item["date"], item["time"])
                    if store.get("appointment_slots", slot) == appointment_id:
                        store.put("appointment_slots", slot, None)
            store.put("appointments", key, item)
            return item

    return router


def _slot_kind(kind, demo):
    return f"demo_{kind}" if demo else kind
