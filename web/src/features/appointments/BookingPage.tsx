import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CalendarCheck2, CalendarDays, Clock3 } from "lucide-react";
import { PageHeading } from "../../components/ui";
import { useClinicCatalog } from "../clinic/catalog";
import { api, ApiError, dateLabel, money } from "../../lib/api-client";
import { useAuth } from "../auth/AuthProvider";
import { appointmentsApi, localDate, type Appointment } from "./store";

function nextDemoDate(days: number[]) {
  const now = Date.now();
  for (let offset = 1; offset <= 7; offset++) {
    const date = localDate(new Date(now + offset * 86400000));
    const weekday = (new Date(`${date}T12:00:00+07:00`).getUTCDay() + 6) % 7;
    if (days.includes(weekday)) return date;
  }
  return "";
}

export default function BookingPage() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const {
    bookableDoctors,
    specialties,
    loading,
    error: catalogError,
  } = useClinicCatalog();
  const [selection, setSelection] = useState({
    doctor: params.get("doctor") || "",
    specialty: params.get("specialty") || "",
  });
  const openServices = specialties.filter((item) =>
    bookableDoctors.some((doctor) => doctor.specialty === item.id),
  );
  const doctor = bookableDoctors.find((item) => item.id === selection.doctor);
  const chosenService = openServices.find(
    (item) => item.id === (doctor?.specialty || selection.specialty),
  );
  const service = chosenService ?? openServices[0];
  const specialty = service?.id || "";
  const visitTopic =
    specialty === params.get("specialty")
      ? service?.details?.topics?.find(
          (item) => item.id === params.get("topic"),
        )
      : undefined;
  const [editedReason, setReason] = useState<string>();
  const unavailableSelection =
    (selection.doctor && !doctor) || (selection.specialty && !chosenService);
  const demoDoctor = bookableDoctors.find(
    (item) => item.specialty === specialty && item.is_demo_booking,
  );
  const demo = Boolean(demoDoctor);
  const [chosenDate, setDate] = useState<string>();
  const date =
    chosenDate ?? (demoDoctor ? nextDemoDate(demoDoctor.demo_days ?? []) : "");
  const [time, setTime] = useState("");
  const [slots, setSlots] = useState<string[]>();
  const [availabilityError, setAvailabilityError] = useState("");
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [booked, setBooked] = useState<Appointment>();
  const [profile, setProfile] = useState<{ name: string; phone: string }>();
  const lastRequest = useRef<{ payload: string; id: string } | null>(null);

  useEffect(() => {
    if (demo) return;
    const controller = new AbortController();
    api<{ name: string; phone: string }>(
      "/health-profile",
      undefined,
      controller.signal,
    )
      .then((value) => {
        if (!controller.signal.aborted) setProfile(value);
      })
      .catch(() => {});
    return () => controller.abort();
  }, [demo]);

  useEffect(() => {
    const controller = new AbortController();
    setSlots(undefined);
    setTime("");
    setAvailabilityError("");
    if (!date || !specialty) return;
    appointmentsApi
      .availability(date, specialty, doctor?.id || "", controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setSlots(value.times);
      })
      .catch((cause: Error) => {
        if (!controller.signal.aborted) setAvailabilityError(cause.message);
      });
    return () => controller.abort();
  }, [date, specialty, doctor?.id, revision]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || !slots?.includes(time)) return;
    setError("");
    const values = new FormData(event.currentTarget);
    const body = {
      date,
      time,
      specialty,
      doctor: doctor?.id || null,
      name: demo
        ? "Người khám thử nghiệm"
        : String(values.get("name") || "").trim(),
      phone: demo ? "0900000000" : String(values.get("phone") || "").trim(),
      reason: demo ? "" : String(values.get("reason") || "").trim(),
      ...(demo ? { demo: true } : {}),
    };
    if (!body.name || !/^(\+84|0)[0-9 ]{8,12}$/.test(body.phone)) {
      setError("Nhập họ tên và số điện thoại Việt Nam hợp lệ.");
      return;
    }
    const payload = JSON.stringify(body);
    if (lastRequest.current?.payload !== payload)
      lastRequest.current = { payload, id: crypto.randomUUID() };
    setSaving(true);
    try {
      setBooked(
        await appointmentsApi.book({
          ...body,
          request_id: lastRequest.current.id,
        }),
      );
    } catch (cause) {
      setError((cause as Error).message);
      if (cause instanceof ApiError && cause.status === 409)
        setRevision((value) => value + 1);
    } finally {
      setSaving(false);
    }
  }

  if (booked)
    return (
      <div className="container page">
        <div className="booking-success panel">
          <span className="success-icon">
            <CalendarCheck2 size={36} aria-hidden="true" />
          </span>
          <h1>
            {booked.is_demo
              ? "Đã tạo lịch thử nghiệm"
              : "Đã gửi yêu cầu đặt lịch"}
          </h1>
          <p>
            {booked.is_demo
              ? "Bạn có thể xem trạng thái trong Lịch hẹn của tôi. Đây là lịch mô phỏng của đồ án."
              : "Phòng khám sẽ xác nhận lịch. Bạn có thể kiểm tra trạng thái trong mục Lịch hẹn của tôi."}
          </p>
          <div className="confirmation-details">
            <strong>{booked.specialty_name}</strong>
            <span>
              {dateLabel(booked.date)} · {booked.time}
            </span>
            <span>
              {booked.is_demo ? "Hồ sơ minh họa" : "BS."} {booked.doctor_name}
            </span>
          </div>
          <Link className="button button-primary" to="/lich-hen">
            Xem lịch hẹn của tôi
          </Link>
        </div>
      </div>
    );
  return (
    <div className="container page">
      <PageHeading
        title="Đặt lịch khám"
        description="Chọn chuyên khoa và khung giờ còn trống."
      />
      {loading && <p role="status">Đang tải chuyên khoa…</p>}
      {catalogError && <p role="alert">{catalogError}</p>}
      {!loading && !catalogError && !openServices.length && (
        <div className="panel profile-summary">
          <h2>Chưa có khung giờ được công bố</h2>
          <p role="status">
            Lịch khám sẽ hiện tại đây khi phòng khám công bố lịch làm việc của
            bác sĩ.
          </p>
          <Link className="text-link" to="/chuyen-khoa">
            Xem các chuyên khoa
          </Link>
        </div>
      )}
      {openServices.length > 0 && (
        <div className="booking-layout">
          <form className="panel profile-form" onSubmit={submit}>
            <fieldset disabled={saving}>
              <legend>Thông tin lịch khám</legend>
              {visitTopic && (
                <p>
                  Nội dung đã chọn: <strong>{visitTopic.title}</strong>
                </p>
              )}
              {demo && (
                <p className="booking-demo-note">
                  Lịch thử nghiệm của đồ án. Hệ thống dùng thông tin người khám
                  mẫu cho yêu cầu này.
                </p>
              )}
              {unavailableSelection && (
                <p role="status">
                  Lựa chọn từ liên kết hiện chưa nhận đặt lịch. Bạn có thể chọn
                  chuyên khoa hoặc bác sĩ khác bên dưới.
                </p>
              )}
              <div className="form-grid">
                <label>
                  Chuyên khoa
                  <select
                    value={specialty}
                    onChange={(event) =>
                      setSelection({
                        specialty: event.target.value,
                        doctor: "",
                      })
                    }
                  >
                    {openServices.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Bác sĩ
                  <select
                    value={doctor?.id || ""}
                    onChange={(event) =>
                      setSelection({ specialty, doctor: event.target.value })
                    }
                  >
                    <option value="">Phòng khám phân công</option>
                    {bookableDoctors
                      .filter((item) => item.specialty === specialty)
                      .map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name}
                          {item.is_demo_booking ? " (minh họa)" : ""}
                        </option>
                      ))}
                  </select>
                </label>
                <label>
                  Ngày khám
                  <input
                    type="date"
                    value={date}
                    onChange={(event) => setDate(event.target.value)}
                    min={localDate()}
                    max={localDate(new Date(Date.now() + 30 * 86400000))}
                    required
                  />
                </label>
              </div>
              {date && !slots && !availabilityError && (
                <p role="status">Đang tải khung giờ…</p>
              )}
              {availabilityError && <p role="alert">{availabilityError}</p>}
              {slots?.length === 0 && (
                <p role="status">Ngày này không còn khung giờ phù hợp.</p>
              )}
              {slots && slots.length > 0 && (
                <div className="button-row" aria-label="Khung giờ còn trống">
                  {slots.map((slot) => (
                    <button
                      className={`button ${time === slot ? "button-primary" : "button-outline"}`}
                      type="button"
                      key={slot}
                      aria-pressed={time === slot}
                      onClick={() => setTime(slot)}
                    >
                      {slot}
                    </button>
                  ))}
                </div>
              )}
            </fieldset>
            {!demo && (
              <fieldset disabled={saving}>
                <legend>Thông tin người khám</legend>
                <div className="form-grid">
                  <label>
                    Họ và tên{" "}
                    <input
                      name="name"
                      defaultValue={profile?.name || user?.name}
                      autoComplete="name"
                      maxLength={100}
                      required
                    />
                  </label>
                  <label>
                    Số điện thoại{" "}
                    <input
                      name="phone"
                      type="tel"
                      defaultValue={profile?.phone}
                      autoComplete="tel"
                      maxLength={15}
                      required
                    />
                  </label>
                </div>
                <label>
                  Lý do khám{" "}
                  <textarea
                    name="reason"
                    rows={3}
                    maxLength={1000}
                    value={editedReason ?? visitTopic?.title ?? ""}
                    onChange={(event) => setReason(event.target.value)}
                  />
                </label>
              </fieldset>
            )}
            {error && (
              <p role="alert" className="error-note">
                {error}
              </p>
            )}
            <button
              className="button button-primary"
              type="submit"
              disabled={saving || !time}
            >
              <CalendarDays size={17} aria-hidden="true" />{" "}
              {saving
                ? "Đang gửi…"
                : demo
                  ? "Tạo lịch thử nghiệm"
                  : "Gửi yêu cầu đặt lịch"}
            </button>
          </form>
          <aside className="panel profile-summary">
            <h2>{service?.name || "Lịch khám"}</h2>
            {!demo && service?.price != null && (
              <p>Giá công bố: {money(service.price)}</p>
            )}
            <p>
              <Clock3 size={16} aria-hidden="true" /> Khung giờ theo giờ Việt
              Nam.
            </p>
          </aside>
        </div>
      )}
    </div>
  );
}
