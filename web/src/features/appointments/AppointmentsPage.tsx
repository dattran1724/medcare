import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CalendarDays, Plus } from "lucide-react";
import { EmptyState, PageHeading } from "../../components/ui";
import { dateLabel, money } from "../../lib/api-client";
import {
  appointmentsApi,
  localDate,
  statusLabels,
  type Appointment,
  type Page,
} from "./store";
import { ConfirmationCountdown } from "./ConfirmationCountdown";

function RescheduleForm({
  item,
  close,
  saved,
}: {
  item: Appointment;
  close: () => void;
  saved: () => void;
}) {
  const [date, setDate] = useState("");
  const [time, setTime] = useState("");
  const [slots, setSlots] = useState<string[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    setSlots(undefined);
    setTime("");
    if (!date || !item.specialty || !item.doctor_id) return;
    const controller = new AbortController();
    appointmentsApi
      .availability(date, item.specialty, item.doctor_id, controller.signal)
      .then(({ times }) => {
        if (!controller.signal.aborted) setSlots(times);
      })
      .catch((cause: Error) => {
        if (!controller.signal.aborted) setError(cause.message);
      });
    return () => controller.abort();
  }, [date, item.specialty, item.doctor_id, revision]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !slots?.includes(time)) return;
    setBusy(true);
    setError("");
    try {
      await appointmentsApi.reschedule(item, date, time);
      saved();
    } catch (cause) {
      setError((cause as Error).message);
      setRevision((value) => value + 1);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="profile-form appointment-reschedule" onSubmit={submit}>
      <p>
        Lịch cũ được giữ cho đến khi hệ thống giữ được giờ mới. Lịch mới cần xác
        nhận lại.
      </p>
      <label>
        Ngày mới
        <input
          type="date"
          value={date}
          min={localDate()}
          required
          disabled={busy}
          onChange={(event) => {
            setDate(event.target.value);
            setError("");
          }}
        />
      </label>
      <label>
        Giờ mới
        <select
          value={time}
          onChange={(event) => setTime(event.target.value)}
          required
          disabled={busy || !slots?.length}
        >
          <option value="">Chọn giờ</option>
          {slots?.map((slot) => (
            <option key={slot}>{slot}</option>
          ))}
        </select>
      </label>
      {slots?.length === 0 && (
        <p role="status">Ngày này không còn giờ phù hợp.</p>
      )}
      {error && <p role="alert">{error}</p>}
      <div className="button-row">
        <button
          type="submit"
          className="button button-primary"
          disabled={busy || !time}
        >
          Xác nhận đổi lịch
        </button>
        <button
          type="button"
          className="button button-outline"
          onClick={close}
          disabled={busy}
        >
          Quay lại
        </button>
      </div>
    </form>
  );
}

export default function AppointmentsPage({
  scope = "patient",
}: {
  scope?: "patient" | "doctor" | "admin";
}) {
  const patient = scope === "patient";
  const [rescheduleId, setRescheduleId] = useState<string>();
  const [notice, setNotice] = useState("");
  const [params, setParams] = useSearchParams();
  const status = params.get("status") || "";
  const offset = Math.max(Number(params.get("offset")) || 0, 0);
  const [page, setPage] = useState<Page>();
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let current: Page | undefined;
    let loading = false;
    setPage(undefined);
    setError("");

    function refresh() {
      if (loading) return;
      loading = true;
      appointmentsApi
        .list(status, offset, controller.signal)
        .then((value) => {
          if (controller.signal.aborted) return;
          if (patient && current) {
            const previous = new Map(
              current.items.map((item) => [item.id, item.status]),
            );
            const changed = value.items.find((item) => {
              const before = previous.get(item.id);
              return before && before !== item.status;
            });
            if (changed) {
              setNotice(
                "Lịch hẹn " +
                  (changed.code || changed.id.slice(0, 10).toUpperCase()) +
                  " · " +
                  statusLabels[changed.status],
              );
            }
          }
          current = value;
          setPage(value);
        })
        .catch((cause: Error) => {
          if (!controller.signal.aborted && !current) setError(cause.message);
        })
        .finally(() => {
          loading = false;
        });
    }

    refresh();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") refresh();
    }, 30000);
    return () => {
      window.clearInterval(timer);
      controller.abort();
    };
  }, [status, offset, revision, patient]);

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
      setNotice(
        action === "confirm" ? "Đã xác nhận lịch hẹn." : "Đã hủy lịch hẹn.",
      );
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
      {notice && <p role="status">{notice}</p>}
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
                <p>Mã hẹn: {item.code || item.id.slice(0, 10).toUpperCase()}</p>
                {item.clinic_location && <p>{item.clinic_location}</p>}
                {item.consultation_fee != null && (
                  <p>Phí khám công bố: {money(item.consultation_fee)}</p>
                )}
                {item.status === "PENDING" && item.confirmation_deadline && (
                  <p>
                    <ConfirmationCountdown
                      deadline={item.confirmation_deadline}
                    />
                  </p>
                )}
                <h2>{item.specialty_name}</h2>
                <p>
                  {item.is_demo ? "Hồ sơ minh họa" : "BS."} {item.doctor_name}
                </p>
                <span className="muted small">Người khám: {item.name}</span>
                {!patient && <p>{item.phone}</p>}
                {item.reason && <p>{item.reason}</p>}
              </div>
              {upcoming &&
                (item.status === "CONFIRMED" || item.status === "PENDING") && (
                  <div className="button-row">
                    {patient &&
                      !item.is_demo &&
                      item.doctor_id &&
                      item.specialty && (
                        <button
                          type="button"
                          className="button button-outline"
                          onClick={() => setRescheduleId(item.id)}
                          disabled={busy || rescheduleId === item.id}
                        >
                          Đổi lịch
                        </button>
                      )}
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
              {rescheduleId === item.id && (
                <RescheduleForm
                  item={item}
                  close={() => setRescheduleId(undefined)}
                  saved={() => {
                    setRescheduleId(undefined);
                    setNotice(
                      "Đã yêu cầu đổi lịch. Giờ mới đang chờ xác nhận.",
                    );
                    setRevision((value) => value + 1);
                  }}
                />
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
