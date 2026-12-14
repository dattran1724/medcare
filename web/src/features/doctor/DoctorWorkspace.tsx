import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CalendarDays,
  ChevronRight,
  ClipboardCheck,
  Inbox,
  LogOut,
  MessagesSquare,
  RefreshCw,
} from "lucide-react";
import {
  Link,
  NavLink,
  Outlet,
  useNavigate,
  useSearchParams,
} from "react-router-dom";
import { Logo } from "../../components/ui";
import { ApiError } from "../../lib/api-client";
import { useAuth } from "../auth/AuthProvider";
import {
  doctorApi,
  doctorHome,
  doctorTime,
  patientLabel,
  type Notice,
  type QueueStatus,
} from "./api";
import "./doctor.css";

const navigation = [
  { path: doctorHome, label: "Ca chờ tiếp nhận", icon: Inbox },
  {
    path: doctorHome + "/dang-phu-trach",
    label: "Ca tôi phụ trách",
    icon: MessagesSquare,
  },
  {
    path: doctorHome + "/da-xu-ly",
    label: "Ca đã xử lý",
    icon: ClipboardCheck,
  },
  { path: doctorHome + "/lich-hen", label: "Lịch hẹn", icon: CalendarDays },
];
const labels = {
  PENDING: "Ca chờ tiếp nhận",
  ACCEPTED: "Ca tôi phụ trách",
  RESOLVED: "Ca đã xử lý",
};
const reasons = {
  USER_REQUEST: "Người dùng yêu cầu gặp bác sĩ",
  DANGER: "Có cảnh báo nguy hiểm",
  CLINICAL_REVIEW: "Cần bác sĩ đánh giá",
};

export default function DoctorWorkspace() {
  const { user, logout } = useAuth();
  const [loggingOut, setLoggingOut] = useState(false);
  const [error, setError] = useState("");
  async function signOut() {
    setLoggingOut(true);
    setError("");
    try {
      await logout();
    } catch {
      setError("Chưa đăng xuất được. Hãy thử lại.");
    } finally {
      setLoggingOut(false);
    }
  }
  return (
    <div className="doctor-shell">
      <a className="skip-link" href="#doctor-main">
        Đến nội dung chính
      </a>
      <aside className="doctor-sidebar">
        <Logo to={doctorHome} label="Medcare — Ca chờ tiếp nhận" />
        <nav aria-label="Điều hướng bác sĩ">
          {navigation.map(({ path, label, icon: Icon }) => (
            <NavLink key={path} to={path} end>
              <Icon size={19} aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="doctor-workspace">
        <header className="doctor-topbar">
          <span>Không gian bác sĩ</span>
          <div>
            <strong>{user?.name}</strong>
            <button
              type="button"
              className="button button-outline button-small"
              disabled={loggingOut}
              onClick={() => void signOut()}
            >
              <LogOut size={16} aria-hidden="true" />
              Đăng xuất
            </button>
          </div>
        </header>
        <main id="doctor-main" className="doctor-main" tabIndex={-1}>
          {error && (
            <p className="error-note" role="alert">
              {error}
            </p>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export function DoctorQueue({ status = "PENDING" }: { status?: QueueStatus }) {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const parsed = Number(params.get("offset"));
  const offset = Number.isSafeInteger(parsed) && parsed > 0 ? parsed : 0;
  const [revision, setRevision] = useState(0);
  const [queue, setQueue] = useState<{ items: Notice[]; total: number }>();
  const [error, setError] = useState("");
  const [acceptError, setAcceptError] = useState("");
  const [accepting, setAccepting] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), [status]);
  useEffect(() => {
    const controller = new AbortController();
    let running = false;
    async function load() {
      if (running || document.hidden) return;
      running = true;
      try {
        const data = await doctorApi.queue(status, offset, controller.signal);
        if (!controller.signal.aborted) {
          setQueue(data);
          setError("");
        }
      } catch {
        if (!controller.signal.aborted)
          setError("Chưa tải được danh sách ca. Hãy thử lại.");
      } finally {
        running = false;
      }
    }
    setQueue(undefined);
    setError("");
    void load();
    const timer = window.setInterval(load, 10000);
    document.addEventListener("visibilitychange", load);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", load);
    };
  }, [status, offset, revision]);
  const rows = new Map<string, Notice>();
  for (const item of queue?.items || []) {
    const key = item.conversation_id + "/" + item.case_id;
    const previous = rows.get(key);
    if (!previous || item.reason === "DANGER") rows.set(key, item);
  }
  const items = [...rows.values()];

  async function accept(item: Notice, destination: string) {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setAccepting(destination);
    setAcceptError("");
    try {
      await doctorApi.accept(
        item.conversation_id,
        item.case_id,
        controller.signal,
      );
      if (!controller.signal.aborted) navigate(destination);
    } catch (cause) {
      if (controller.signal.aborted) return;
      if (
        cause instanceof ApiError &&
        (cause.status === 409 || cause.status === 404)
      ) {
        setAcceptError(
          "Ca không còn chờ tiếp nhận hoặc đang được bác sĩ khác xử lý. Danh sách đã được tải lại.",
        );
        setRevision((value) => value + 1);
      } else {
        setAcceptError("Chưa tiếp nhận được ca. Hãy thử lại.");
      }
    } finally {
      request.current = null;
      setAccepting("");
    }
  }
  return (
    <>
      <div className="doctor-heading">
        <div>
          <h1>Không gian bác sĩ</h1>
          <p className="muted">Theo dõi các ca tư vấn của phòng khám.</p>
        </div>
        <button
          type="button"
          className="button button-outline button-small"
          onClick={() => setRevision((value) => value + 1)}
        >
          <RefreshCw size={16} aria-hidden="true" /> Làm mới
        </button>
      </div>
      <section className="doctor-panel" aria-labelledby="doctor-queue-title">
        <div className="doctor-panel-heading">
          <h2 id="doctor-queue-title">{labels[status]}</h2>
          {queue && (
            <span>
              {queue.total} {status === "PENDING" ? "ca" : "yêu cầu"}
            </span>
          )}
        </div>
        {error && (
          <p role="alert" className="doctor-empty">
            {error}
          </p>
        )}
        {acceptError && (
          <p role="alert" className="doctor-empty">
            {acceptError}
          </p>
        )}
        {!queue && !error && (
          <p role="status" className="doctor-empty">
            Đang tải danh sách ca…
          </p>
        )}
        {queue && !items.length && (
          <p className="doctor-empty">Chưa có ca ở mục này.</p>
        )}
        <ul className="doctor-queue">
          {items.map((item) => {
            const destination = `${doctorHome}/ca/${encodeURIComponent(item.conversation_id)}/${encodeURIComponent(item.case_id)}`;
            return (
              <li key={item.conversation_id + "/" + item.case_id}>
                <Link to={destination}>
                  <div>
                    <strong
                      className={
                        status === "PENDING" && item.reason === "DANGER"
                          ? "doctor-danger-text"
                          : undefined
                      }
                    >
                      {status === "PENDING" && item.reason === "DANGER" && (
                        <AlertTriangle size={17} aria-hidden="true" />
                      )}
                      {status === "PENDING"
                        ? reasons[item.reason]
                        : labels[status]}
                    </strong>
                    <small>{patientLabel(item.patient)}</small>
                  </div>
                  <time
                    dateTime={
                      item.resolved_at || item.accepted_at || item.created_at
                    }
                  >
                    {doctorTime(
                      item.resolved_at || item.accepted_at || item.created_at,
                    )}
                  </time>
                  <ChevronRight size={18} aria-hidden="true" />
                </Link>
                {status === "PENDING" && (
                  <button
                    type="button"
                    className="button button-primary button-small"
                    disabled={!!accepting}
                    onClick={() => void accept(item, destination)}
                  >
                    {accepting === destination
                      ? "Đang tiếp nhận…"
                      : "Tiếp nhận"}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
        {queue && (offset > 0 || offset + 20 < queue.total) && (
          <nav className="doctor-pagination" aria-label="Phân trang yêu cầu">
            <button
              type="button"
              className="button button-outline button-small"
              disabled={offset === 0}
              onClick={() =>
                setParams({ offset: String(Math.max(0, offset - 20)) })
              }
            >
              Trang trước
            </button>
            <button
              type="button"
              className="button button-outline button-small"
              disabled={offset + 20 >= queue.total}
              onClick={() => setParams({ offset: String(offset + 20) })}
            >
              Trang sau
            </button>
          </nav>
        )}
      </section>
    </>
  );
}
