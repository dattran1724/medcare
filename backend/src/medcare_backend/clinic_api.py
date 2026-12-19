"""Published clinic content and appointment booking for authenticated accounts."""
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import AnyHttpUrl, Field, StringConstraints, ValidationError, model_validator

from medcare_backend.auth import Account, find_account, require_role
from medical_chatbot.schemas.base import NonEmpty, Schema

VN = timezone(timedelta(hours=7))
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
Time = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]
Day = Annotated[int, Field(ge=0, le=6)]
Status = Literal["PENDING", "CONFIRMED", "CANCELLED", "EXPIRED"]
ACTIVE = {"PENDING", "CONFIRMED"}
CONFIRMATION_WINDOW = timedelta(hours=24)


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
    location: Annotated[NonEmpty, Field(max_length=250)] | None = None
    details: SpecialtyDetails | None = None


ProfileLine = Annotated[NonEmpty, Field(max_length=220)]


class ProfileMilestone(Schema):
    period: NonEmpty = Field(max_length=60)
    title: ProfileLine
    organization: ProfileLine | None = None
    description: ProfileLine | None = None


class DoctorProfile(Schema):
    position: ProfileLine | None = None
    department: ProfileLine | None = None
    profile_source_url: AnyHttpUrl | None = None
    visit_process: list[ProfileLine] = Field(default_factory=list, max_length=6)
    visit_preparation: list[ProfileLine] = Field(default_factory=list, max_length=6)
    training_history: list[ProfileMilestone] = Field(default_factory=list, max_length=12)
    career_history: list[ProfileMilestone] = Field(default_factory=list, max_length=12)
    focus_areas: list[ProfileLine] = Field(default_factory=list, max_length=6)
    patient_groups: list[ProfileLine] = Field(default_factory=list, max_length=4)
    qualifications: list[ProfileLine] = Field(default_factory=list, max_length=8)
    work_history: list[ProfileLine] = Field(default_factory=list, max_length=8)


class Clinician(DoctorProfile):
    sample_profile_id: Slug | None = None
    portrait_url: AnyHttpUrl | None = None
    email: NonEmpty
    specialty: Slug
    title: NonEmpty = Field(max_length=120)
    description: str = Field(default="", max_length=1600)
    experience: str = Field(default="", max_length=120)
    days: list[Day] = Field(max_length=7)
    times: list[Time] = Field(max_length=24)
    date_overrides: dict[date, list[Time]] = Field(default_factory=dict, max_length=90)

    @model_validator(mode="after")
    def validate_overrides(self):
        for times in self.date_overrides.values():
            if len(times) > 24 or len(times) != len(set(times)):
                raise ValueError("Mỗi ngày có tối đa 24 giờ khác nhau.")
        return self


class Article(Schema):
    id: Slug
    title: NonEmpty = Field(max_length=160)
    category: NonEmpty = Field(max_length=80)
    excerpt: NonEmpty = Field(max_length=350)
    paragraphs: list[Annotated[NonEmpty, Field(max_length=3000)]] = Field(min_length=1, max_length=15)
    source_url: AnyHttpUrl | None = None


class SampleDoctor(DoctorProfile):
    id: Slug
    name: NonEmpty = Field(max_length=100)
    specialty: Slug
    title: NonEmpty = Field(max_length=120)
    description: NonEmpty = Field(max_length=600)
    portrait: Literal["an", "linh", "minh"] | None = None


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
        samples = {item.id: item.specialty for item in self.sample_doctors}
        linked = [doctor for doctor in self.doctors if doctor.sample_profile_id]
        if (len({doctor.sample_profile_id for doctor in linked}) != len(linked)
                or ("sample_doctors" in self.model_fields_set
                    and any(samples.get(doctor.sample_profile_id) != doctor.specialty for doctor in linked))):
            raise ValueError("Each linked sample needs a unique doctor in the same specialty")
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


class RescheduleRequest(Schema):
    date: date
    time: Time
    previous_date: date
    previous_time: Time


def _catalog(store):
    return Catalog.model_validate(store.get("clinic_catalog", ("published",), {}))


def _doctors(store, catalog):
    for profile in catalog.doctors:
        account = store.get("auth_users", (profile.email.lower(),))
        if account and account["role"] == "DOCTOR":
            yield account, profile


def _has_schedule(profile):
    if profile.days and profile.times:
        return True
    today = datetime.now(VN).date()
    end = today + timedelta(days=30)
    return any(today <= day <= end and hours for day, hours in profile.date_overrides.items())


def _demo_doctor(catalog, doctors):
    schedule = catalog.demo_schedule
    if schedule is None or any(_has_schedule(profile) for _, profile in doctors):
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
                  if _has_schedule(profile) and profile.specialty == specialty
                  and (doctor_id is None or account["id"] == doctor_id)]
    sample = _demo_doctor(catalog, doctors)
    if sample and sample.specialty == specialty and (doctor_id is None or sample.id == doctor_id):
        candidates.append(({"id": sample.id, "name": sample.name, "is_demo": True}, catalog.demo_schedule))
    if doctor_id and not candidates:
        raise HTTPException(404, "Bác sĩ không có lịch cho chuyên khoa này.")
    return candidates


def _open_times(candidates, day, now, occupied):
    for account, profile in candidates:
        hours = _hours_for_day(profile, day)
        yield account, [hour for hour in sorted(set(hours))
                        if _future(day, hour, now) and (account["id"], hour) not in occupied]


def _hours_for_day(profile, day):
    if isinstance(profile, Clinician) and day in profile.date_overrides:
        return profile.date_overrides[day]
    return profile.times if day.weekday() in profile.days else []


def _guard_booking(store):
    # Catalog edits and booking writes share a version check on Atlas.
    key = ("booking_revision",)
    store.put("clinic_catalog", key, store.get("clinic_catalog", key, 0) + 1)


def _appointment_keys(item, day, hour):
    return [(_slot_kind(role, item.get("is_demo")), item[f"{role}_id"], day, hour)
            for role in ("doctor", "patient")]


def _release_slots(store, item):
    for slot in _appointment_keys(item, item["date"], item["time"]):
        if store.get("appointment_slots", slot) == item["id"]:
            store.put("appointment_slots", slot, None)


def _deadline(day, hour, now):
    start = datetime.combine(day, time.fromisoformat(hour), VN)
    return min(now + CONFIRMATION_WINDOW, start).astimezone(timezone.utc).isoformat()


def _expire_pending(store):
    cutoff = datetime.now(timezone.utc).isoformat()
    with store.transaction():
        for appointment_id in store.expired_appointment_ids(cutoff):
            key = (appointment_id,)
            item = store.get("appointments", key)
            if item and item["status"] == "PENDING" and item.get("confirmation_deadline", "z") <= cutoff:
                _release_slots(store, item)
                item.update(status="EXPIRED", updated_at=cutoff, updated_by=None)
                store.put("appointments", key, item)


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
            samples_by_id = {item.id: item for item in content.sample_doctors}
            doctors = [{"id": account["id"], "name": account["name"], "specialty": profile.specialty,
                        "title": profile.title, "description": profile.description, "experience": profile.experience,
                        "accepts_booking": _has_schedule(profile), "portrait_url": profile.portrait_url,
                        **({"sample_profile_id": profile.sample_profile_id,
                            "portrait": samples_by_id[profile.sample_profile_id].portrait}
                           if profile.sample_profile_id else {}),
                        **profile.model_dump(include=set(DoctorProfile.model_fields))}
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
        _expire_pending(store)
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
            if "sample_doctors" not in body.model_fields_set:
                body.sample_doctors = current.sample_doctors
            try:
                body = Catalog.model_validate(body.model_dump(mode="json"))
            except ValidationError as error:
                raise HTTPException(422, "Liên kết hồ sơ bác sĩ minh họa không hợp lệ.") from error
            _guard_booking(store)
            published = {account["id"]: profile for account, profile in _doctors(store, body)}
            now = datetime.now(VN)
            conflicts = []
            for appointment in store.active_appointments(now.date().isoformat()):
                day = date.fromisoformat(appointment["date"])
                hour = appointment["time"]
                if appointment.get("is_demo") or not _future(day, hour, now):
                    continue
                profile = published.get(appointment["doctor_id"])
                if not profile or profile.specialty != appointment["specialty"] or hour not in _hours_for_day(profile, day):
                    code = appointment.get("code") or appointment["id"][:10].upper()
                    conflicts.append(f"{day.strftime('%d/%m/%Y')} {hour} ({code})")
            if conflicts:
                summary = ", ".join(conflicts[:5])
                if len(conflicts) > 5:
                    summary += f" và {len(conflicts) - 5} lịch khác"
                raise HTTPException(409, f"Cần xử lý các lịch đã đặt trước khi thay đổi: {summary}.")
            body.revision += 1
            store.put("clinic_catalog", ("published",), body.model_dump(mode="json"))
            return body

    @router.get("/appointments/availability")
    def availability(date: date, specialty: Slug, response: Response, doctor: str | None = None):
        response.headers["Cache-Control"] = "no-store"
        now = datetime.now(VN)
        if not _window(date, now):
            raise HTTPException(422, "Chọn ngày trong 30 ngày tới.")
        _expire_pending(store)
        with store.transaction():
            candidates = _candidates(store, _catalog(store), specialty, doctor)
            booked = store.occupied_slots(date.isoformat())
            return {"times": sorted({time for _, times in _open_times(candidates, date, now, booked)
                                     for time in times})}

    @router.get("/appointments/next")
    def next_available(specialty: Slug, response: Response, doctor: str):
        response.headers["Cache-Control"] = "no-store"
        _expire_pending(store)
        now = datetime.now(VN)
        with store.transaction():
            candidates = _candidates(store, _catalog(store), specialty, doctor)
            for offset in range(31):
                day = now.date() + timedelta(days=offset)
                if not any(times for _, times in _open_times(candidates, day, now, set())):
                    continue
                occupied = store.occupied_slots(day.isoformat())
                if any(times for _, times in _open_times(candidates, day, now, occupied)):
                    return {"date": day.isoformat()}
        return {"date": None}

    @router.post("/appointments", status_code=201)
    def book(body: AppointmentRequest, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        _expire_pending(store)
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
            _guard_booking(store)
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
                service = next(s for s in content.specialties if s.id == body.specialty)
                item.update(id=uuid4().hex, patient_id=patient.id, doctor_id=account["id"], doctor_name=account["name"],
                            specialty_name=service.name,
                            code=uuid4().hex[:10].upper(),
                            confirmation_deadline=_deadline(body.date, body.time, now),
                            status="PENDING", created_at=now.astimezone(timezone.utc).isoformat())
                if body.demo:
                    item["is_demo"] = True
                else:
                    item.update(clinic_location=service.location, consultation_fee=service.price)
                store.put("appointments", (item["id"],), item)
                store.put("appointment_slots", doctor_slot, item["id"])
                store.put("appointment_slots", patient_slot, item["id"])
                store.put("appointment_requests", key, {"id": item["id"], "fingerprint": fingerprint})
                return item
            raise HTTPException(409, "Khung giờ đã hết. Hãy chọn giờ khác.")

    @router.post("/appointments/{appointment_id}/reschedule")
    def reschedule(appointment_id: str, body: RescheduleRequest, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        _expire_pending(store)
        with store.transaction():
            account = require_role(store, request, "PATIENT")
            key = (appointment_id,)
            item = store.get("appointments", key)
            if not item or item["patient_id"] != account.id:
                raise HTTPException(404, "Không tìm thấy lịch hẹn.")
            now = datetime.now(VN)
            if (item["status"] not in ACTIVE or item.get("is_demo") or
                    not _future(date.fromisoformat(item["date"]), item["time"], now)):
                raise HTTPException(409, "Lịch này không thể đổi giờ.")
            current = (item["date"], item["time"])
            target = (body.date.isoformat(), body.time)
            if current == target:
                return item
            if current != (body.previous_date.isoformat(), body.previous_time):
                raise HTTPException(409, "Lịch đã thay đổi. Hãy tải lại trước khi đổi giờ.")
            if not _window(body.date, now) or not _future(body.date, body.time, now):
                raise HTTPException(422, "Chọn khung giờ chưa qua trong 30 ngày tới.")
            _guard_booking(store)
            candidates = _candidates(store, _catalog(store), item["specialty"], item["doctor_id"])
            if not any(body.time in hours for _, hours in _open_times(candidates, body.date, now, set())):
                raise HTTPException(409, "Giờ mới không còn mở. Lịch cũ vẫn được giữ.")
            slots = _appointment_keys(item, *target)
            if any(store.get("appointment_slots", slot) for slot in slots):
                raise HTTPException(409, "Giờ mới đã có người đặt hoặc trùng lịch của bạn. Lịch cũ vẫn được giữ.")
            for slot in slots:
                store.put("appointment_slots", slot, appointment_id)
            _release_slots(store, item)
            item.update(date=target[0], time=target[1], status="PENDING",
                        confirmation_deadline=_deadline(body.date, body.time, now),
                        updated_by=account.id, updated_at=now.astimezone(timezone.utc).isoformat())
            store.put("appointments", key, item)
            return item

    @router.get("/appointments")
    def appointments(request: Request, response: Response, status: Status | None = None,
                     offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            account = _audience(store, request)
        _expire_pending(store)
        with store.transaction():
            field = {"PATIENT": "patient_id", "DOCTOR": "doctor_id"}.get(account.role)
            items, total = store.list_appointments(offset, limit, status=status, field=field, owner=account.id)
            return {"items": items, "total": total}

    @router.post("/appointments/{appointment_id}/{action}")
    def change_appointment(appointment_id: str, action: Literal["confirm", "cancel"], request: Request,
                           response: Response):
        response.headers["Cache-Control"] = "no-store"
        _expire_pending(store)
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
            now = datetime.now(VN)
            if (item["status"] not in ACTIVE or not _future(date.fromisoformat(item["date"]), item["time"], now)
                    or (item["status"] == "PENDING" and
                        item.get("confirmation_deadline", "z") <= now.astimezone(timezone.utc).isoformat())):
                raise HTTPException(409, "Lịch đã hủy, hết hạn hoặc qua giờ hẹn.")
            _guard_booking(store)
            item.update(status=target, updated_by=account.id, updated_at=datetime.now(timezone.utc).isoformat())
            if target == "CANCELLED":
                _release_slots(store, item)
            store.put("appointments", key, item)
            return item

    return router


def _slot_kind(kind, demo):
    return f"demo_{kind}" if demo else kind
