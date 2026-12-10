import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  CalendarCheck2,
  CalendarDays,
  Check,
  Clock3,
  ShieldCheck,
} from "lucide-react";
import { DemoNote, PageHeading } from "../../components/ui";
import { doctors, specialties } from "../clinic/data";
import { dateLabel, money } from "../../lib/api-client";
import { readSession } from "../../lib/storage";
import {
  canBook,
  getAppointments,
  localDate,
  saveAppointments,
  slots,
  type Appointment,
} from "./store";

export default function BookingPage() {
  const [params] = useSearchParams();
  const selectedDoctor = doctors.find(
    (item) => item.id === params.get("doctor"),
  );
  const [specialty, setSpecialty] = useState(
    selectedDoctor?.specialty || params.get("specialty") || "general",
  );
  const [doctor, setDoctor] = useState(selectedDoctor?.id || "");
  const [date, setDate] = useState("");
  const [time, setTime] = useState("");
  const [error, setError] = useState("");
  const [booked, setBooked] = useState<Appointment | null>(null);
  const profile = readSession<{ name?: string; phone?: string }>("profile", {});
  const service =
    specialties.find((item) => item.id === specialty) || specialties[0];
  const doctorName = doctors.find((item) => item.id === doctor)?.name;
  const end = new Date();
  end.setDate(end.getDate() + 30);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const values = new FormData(event.currentTarget);
    const name = String(values.get("name") || "").trim();
    const phone = String(values.get("phone") || "").trim();
    if (!name || !/^(\+84|0)[\d\s]{8,12}$/.test(phone)) {
      setError("Nhập họ tên và số điện thoại Việt Nam hợp lệ.");
      return;
    }
    if (!canBook(date, time) || !slots.includes(time)) {
      setError(
        "Chọn ngày trong 30 ngày tới (Thứ 2 – Thứ 7) và một khung giờ còn hiệu lực.",
      );
      return;
    }
    const current = getAppointments();
    if (
      current.some(
        (item) =>
          item.date === date &&
          item.time === time &&
          item.doctor === doctor &&
          item.status !== "CANCELLED",
      )
    ) {
      setError(
        "Khung giờ này đã được đặt trong phiên demo. Hãy chọn giờ khác.",
      );
      return;
    }
    const appointment: Appointment = {
      id: crypto.randomUUID(),
      name,
      phone,
      specialty,
      doctor,
      date,
      time,
      reason: String(values.get("reason") || "").trim(),
      status: "PENDING",
    };
    try {
      saveAppointments([...current, appointment]);
      setBooked(appointment);
    } catch (cause) {
      setError((cause as Error).message);
    }
  }
  if (booked)
    return (
      <div className="container page">
        <div className="booking-success panel">
          <span className="success-icon">
            <CalendarCheck2 size={36} aria-hidden="true" />
          </span>
          <h1>Đã lưu lịch hẹn demo</h1>
          <p>
            Yêu cầu của {booked.name} đang chờ xác nhận trong phiên minh họa.
          </p>
          <div className="confirmation-details">
            <strong>{service.name}</strong>
            <span>
              {dateLabel(booked.date)} · {booked.time}
            </span>
            <span>
              {doctorName ? `BS. ${doctorName}` : "Phòng khám phân công bác sĩ"}
            </span>
          </div>
          <DemoNote>
            Lịch này chỉ lưu trong tab trình duyệt. Chưa gửi đến phòng khám hoặc
            MongoDB.
          </DemoNote>
          <div className="button-row">
            <Link className="button button-primary" to="/lich-hen">
              Xem lịch hẹn của tôi
            </Link>
            <Link className="button button-outline" to="/">
              Về trang chủ
            </Link>
          </div>
        </div>
      </div>
    );
  return (
    <div className="container page">
      <PageHeading
        title="Đặt lịch khám"
        description="Chọn thời gian phù hợp. MedCare đồng hành cùng bạn từ bước đầu tiên."
      />
      <div className="booking-layout">
        <form className="panel booking-form" onSubmit={submit}>
          <div className="form-section">
            <h2>
              <span>1</span> Chọn dịch vụ & thời gian
            </h2>
            <div className="form-grid">
              <label>
                Chuyên khoa
                <select
                  name="specialty"
                  value={specialty}
                  onChange={(event) => {
                    setSpecialty(event.target.value);
                    setDoctor("");
                    setTime("");
                  }}
                >
                  {specialties.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Bác sĩ
                <select
                  name="doctor"
                  value={doctor}
                  onChange={(event) => setDoctor(event.target.value)}
                >
                  <option value="">Phòng khám phân công</option>
                  {doctors
                    .filter((item) => item.specialty === specialty)
                    .map((item) => (
                      <option key={item.id} value={item.id}>
                        BS. {item.name}
                      </option>
                    ))}
                </select>
              </label>
            </div>
            <label>
              Ngày khám
              <input
                name="date"
                type="date"
                required
                min={localDate()}
                max={localDate(end)}
                value={date}
                onChange={(event) => {
                  setDate(event.target.value);
                  setTime("");
                }}
              />
            </label>
            <fieldset className="slot-fieldset">
              <legend>Khung giờ</legend>
              <div className="slots">
                {slots.map((slot) => (
                  <label
                    key={slot}
                    className={`slot ${time === slot ? "selected" : ""} ${!date || !canBook(date, slot) ? "disabled" : ""}`}
                  >
                    <input
                      type="radio"
                      name="time"
                      value={slot}
                      checked={time === slot}
                      disabled={!date || !canBook(date, slot)}
                      onChange={() => setTime(slot)}
                      required
                    />
                    <Clock3 size={14} aria-hidden="true" />
                    {slot}
                  </label>
                ))}
              </div>
            </fieldset>
          </div>
          <div className="form-section">
            <h2>
              <span>2</span> Thông tin người khám
            </h2>
            <div className="form-grid">
              <label>
                Họ và tên
                <input
                  name="name"
                  autoComplete="name"
                  required
                  maxLength={100}
                  defaultValue={profile.name}
                  placeholder="Nguyễn Văn An…"
                />
              </label>
              <label>
                Số điện thoại
                <input
                  name="phone"
                  autoComplete="tel"
                  type="tel"
                  required
                  maxLength={15}
                  defaultValue={profile.phone}
                  placeholder="0901 234 567…"
                />
              </label>
            </div>
            <label>
              Lý do khám
              <textarea
                name="reason"
                rows={3}
                maxLength={1000}
                placeholder="Chia sẻ ngắn gọn vấn đề bạn muốn trao đổi…"
              />
            </label>
          </div>
          <div role="alert">
            {error ? <p className="error-note">{error}</p> : null}
          </div>
          <button className="button button-primary" type="submit">
            <CalendarDays size={18} aria-hidden="true" /> Lưu yêu cầu đặt lịch
          </button>
          <DemoNote>
            Chế độ demo: chưa có API đặt lịch và xác thực tài khoản.
          </DemoNote>
        </form>
        <aside className="booking-aside">
          <div className="panel booking-summary">
            <span className="feature-label">Lịch hẹn của bạn</span>
            <h2>{service.name}</h2>
            <p>
              {doctorName ? `BS. ${doctorName}` : "Phòng khám phân công bác sĩ"}
            </p>
            <div className="summary-row">
              <CalendarDays size={18} aria-hidden="true" />
              <span>{date ? dateLabel(date) : "Chưa chọn ngày"}</span>
            </div>
            <div className="summary-row">
              <Clock3 size={18} aria-hidden="true" />
              <span>{time || "Chưa chọn khung giờ"}</span>
            </div>
            <div className="price-row">
              <span>Phí khám tham khảo</span>
              <strong>{money(service.price)}</strong>
            </div>
            <small>Giá minh họa. Chưa thu phí hoặc thanh toán.</small>
          </div>
          <div className="booking-help">
            <ShieldCheck size={24} aria-hidden="true" />
            <h3>Trước khi đến khám</h3>
            <p>
              <Check size={15} aria-hidden="true" /> Mang theo kết quả khám
              trước đây
            </p>
            <p>
              <Check size={15} aria-hidden="true" /> Chuẩn bị danh sách thuốc
              đang dùng
            </p>
            <Link to="/cam-nang/prepare" className="text-link">
              Xem hướng dẫn chuẩn bị
            </Link>
          </div>
        </aside>
      </div>
    </div>
  );
}
