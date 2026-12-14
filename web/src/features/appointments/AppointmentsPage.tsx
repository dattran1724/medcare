import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CalendarDays, Plus } from "lucide-react";
import { EmptyState, PageHeading } from "../../components/ui";
import { dateLabel } from "../../lib/api-client";
import { appointmentsApi, statusLabels, type Page } from "./store";

export default function AppointmentsPage({
  scope = "patient",
}: {
  scope?: "patient" | "doctor" | "admin";
}) {
  const patient = scope === "patient";
  const [params, setParams] = useSearchParams();
  const status = params.get("status") || "";
  const offset = Math.max(Number(params.get("offset")) || 0, 0);
  const [page, setPage] = useState<Page>();
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setPage(undefined);
    setError("");
    appointmentsApi
      .list(status, offset, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setPage(value);
      })
      .catch((cause: Error) => {
        if (!controller.signal.aborted) setError(cause.message);
      });
    return () => controller.abort();
  }, [status, offset, revision]);

  async function change(id: string, action: "confirm" | "cancel") {
    if (
      busy ||
      (action === "cancel" && !window.confirm("Bạn muốn hủy lịch hẹn này?"))
    )
      return;
    setBusy(true);
    setError("");
    try {
      await appointmentsApi.change(id, action);
      setRevision((value) => value + 1);
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={patient ? "container page" : undefined}>
      <PageHeading
        title={
          patient
            ? "Lịch hẹn của tôi"
            : scope === "doctor"
              ? "Lịch hẹn phụ trách"
              : "Lịch hẹn phòng khám"
        }
        description={
          scope === "doctor"
            ? "Xem và xác nhận lịch hẹn được phân công cho bạn."
            : "Theo dõi trạng thái và thời gian hẹn khám."
        }
      >
        {patient && (
          <Link className="button button-primary" to="/dat-lich">
            <Plus size={18} aria-hidden="true" /> Đặt lịch mới
          </Link>
        )}
      </PageHeading>
      <div className="tabs" aria-label="Lọc lịch hẹn">
        {[["", "Tất cả"], ...Object.entries(statusLabels)].map(
          ([key, label]) => (
            <button
              type="button"
              key={key}
              className={status === key ? "active" : ""}
              aria-pressed={status === key}
              onClick={() => setParams(key ? { status: key } : {})}
            >
              {label}
            </button>
          ),
        )}
      </div>
      {error && (
        <div className="error-note">
          <p role="alert">{error}</p>
          <button
            type="button"
            className="button button-outline"
            onClick={() => setRevision((value) => value + 1)}
          >
            Tải lại
          </button>
        </div>
      )}
      {!page && !error && <p role="status">Đang tải lịch hẹn…</p>}
      {page && !page.items.length && (
        <EmptyState
          icon={<CalendarDays size={40} aria-hidden="true" />}
          title="Chưa có lịch hẹn trong mục này"
        >
          <p>
            {scope === "doctor"
              ? "Lịch được phân công cho bạn sẽ xuất hiện tại đây."
              : "Yêu cầu đặt lịch sẽ xuất hiện ở đây."}
          </p>
        </EmptyState>
      )}
      <div className="appointment-list">
        {page?.items.map((item) => {
          const upcoming =
            new Date(`${item.date}T${item.time}:00+07:00`).getTime() >
            Date.now();
          return (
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
                {item.is_demo && <p>Lịch thử nghiệm</p>}
                <h2>{item.specialty_name}</h2>
                <p>
                  {item.is_demo ? "Hồ sơ minh họa" : "BS."} {item.doctor_name}
                </p>
                <span className="muted small">Người khám: {item.name}</span>
                {!patient && <p>{item.phone}</p>}
                {item.reason && <p>{item.reason}</p>}
              </div>
              {upcoming && item.status !== "CANCELLED" && (
                <div className="button-row">
                  {!patient && item.status === "PENDING" && (
                    <button
                      type="button"
                      className="button button-primary"
                      disabled={busy}
                      onClick={() => void change(item.id, "confirm")}
                    >
                      Xác nhận
                    </button>
                  )}
                  <button
                    type="button"
                    className="button button-outline"
                    disabled={busy}
                    onClick={() => void change(item.id, "cancel")}
                  >
                    Hủy lịch
                  </button>
                </div>
              )}
            </article>
          );
        })}
      </div>
      {page && (offset > 0 || page.total > 20) && (
        <nav className="button-row" aria-label="Phân trang lịch hẹn">
          <button
            type="button"
            className="button button-outline"
            disabled={!offset}
            onClick={() =>
              setParams({
                ...(status ? { status } : {}),
                offset: String(Math.max(0, offset - 20)),
              })
            }
          >
            Trang trước
          </button>
          <button
            type="button"
            className="button button-outline"
            disabled={offset + 20 >= page.total}
            onClick={() =>
              setParams({
                ...(status ? { status } : {}),
                offset: String(offset + 20),
              })
            }
          >
            Trang sau
          </button>
        </nav>
      )}
    </div>
  );
}
