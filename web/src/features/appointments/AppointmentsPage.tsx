import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CalendarDays, Plus } from "lucide-react";
import { DemoNote, EmptyState, PageHeading } from "../../components/ui";
import { dateLabel } from "../../lib/api-client";
import { doctors, specialties } from "../clinic/data";
import { getAppointments, saveAppointments } from "./store";

export const statusLabels = {
  PENDING: "Chờ xác nhận",
  CONFIRMED: "Đã xác nhận",
  CANCELLED: "Đã hủy",
};
export default function AppointmentsPage() {
  const [appointments, setAppointments] = useState(getAppointments);
  const [params, setParams] = useSearchParams();
  const filter = params.get("status") || "ALL";
  const [error, setError] = useState("");
  function cancel(id: string) {
    if (!window.confirm("Bạn muốn hủy lịch hẹn demo này?")) return;
    const next = appointments.map((item) =>
      item.id === id ? { ...item, status: "CANCELLED" as const } : item,
    );
    try {
      saveAppointments(next);
      setAppointments(next);
    } catch (cause) {
      setError((cause as Error).message);
    }
  }
  const visible = appointments.filter(
    (item) => filter === "ALL" || item.status === filter,
  );
  return (
    <div className="container page">
      <PageHeading
        title="Lịch hẹn của tôi"
        description="Theo dõi các yêu cầu đặt lịch và chuẩn bị cho buổi khám sắp tới."
      >
        <Link className="button button-primary" to="/dat-lich">
          <Plus size={18} aria-hidden="true" /> Đặt lịch mới
        </Link>
      </PageHeading>
      <div className="tabs" aria-label="Lọc lịch hẹn">
        {[["ALL", "Tất cả"], ...Object.entries(statusLabels)].map(
          ([key, label]) => (
            <button
              type="button"
              key={key}
              className={filter === key ? "active" : ""}
              aria-pressed={filter === key}
              onClick={() => setParams(key === "ALL" ? {} : { status: key })}
            >
              {label}
            </button>
          ),
        )}
      </div>
      {error ? (
        <p role="alert" className="error-note">
          {error}
        </p>
      ) : null}
      {visible.length ? (
        <div className="appointment-list">
          {visible.toReversed().map((item) => (
            <article className="panel appointment-card" key={item.id}>
              <div className="appointment-date">
                <CalendarDays size={22} aria-hidden="true" />
                <strong>{dateLabel(item.date)}</strong>
                <span>{item.time}</span>
              </div>
              <div>
                <span className={`badge status-${item.status.toLowerCase()}`}>
                  {statusLabels[item.status]}
                </span>
                <h2>
                  {specialties.find((s) => s.id === item.specialty)?.name}
                </h2>
                <p>
                  {doctors.find((doctor) => doctor.id === item.doctor)?.name ||
                    "Phòng khám phân công bác sĩ"}
                </p>
                <span className="muted small">Người khám: {item.name}</span>
                {item.reason ? <p>{item.reason}</p> : null}
              </div>
              {item.status !== "CANCELLED" ? (
                <button
                  className="button button-outline"
                  onClick={() => cancel(item.id)}
                >
                  Hủy lịch
                </button>
              ) : null}
            </article>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={<CalendarDays size={40} aria-hidden="true" />}
          title="Chưa có lịch hẹn trong mục này"
        >
          <p>Chọn bác sĩ và thời gian phù hợp để tạo lịch hẹn đầu tiên.</p>
          <Link className="button button-primary" to="/dat-lich">
            Đặt lịch khám
          </Link>
        </EmptyState>
      )}
      <DemoNote>
        Lịch hẹn chỉ lưu trong phiên demo của tab này, chưa đồng bộ máy chủ.
      </DemoNote>
    </div>
  );
}
