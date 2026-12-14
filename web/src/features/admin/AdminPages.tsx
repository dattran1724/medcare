import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Plus,
  ShieldCheck,
  Stethoscope,
  UserRound,
  Users,
  X,
} from "lucide-react";
import { api } from "../../lib/api-client";
import { PageHeading } from "../../components/ui";
import type { Account, Role } from "../auth/AuthProvider";

const roleLabels: Record<Role, string> = {
  PATIENT: "Người dùng",
  DOCTOR: "Bác sĩ",
  ADMIN: "Quản trị viên",
};
type Accounts = {
  items: Account[];
  total: number;
  counts: Partial<Record<Role, number>>;
};

function useAccounts(role = "", offset = 0, revision = 0, limit = 20) {
  const [data, setData] = useState<Accounts | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    const query = new URLSearchParams({
      offset: String(offset),
      limit: String(limit),
    });
    if (role) query.set("role", role);
    api<Accounts>(`/auth/accounts?${query}`, undefined, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setData(result);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError((cause as Error).message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [role, offset, revision, limit]);
  return { data, error, loading };
}

function AccountTable({ items }: { items: Account[] }) {
  return (
    <div
      className="admin-table-scroll"
      tabIndex={0}
      role="region"
      aria-label="Danh sách tài khoản"
    >
      <table className="admin-table">
        <caption className="sr-only">
          Danh sách tài khoản Medcare và vai trò
        </caption>
        <thead>
          <tr>
            <th scope="col">Họ và tên</th>
            <th scope="col">Email</th>
            <th scope="col">Vai trò</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id}>
              <td>
                <span className="admin-person">
                  <span className="admin-person-initial" aria-hidden="true">
                    {item.name.charAt(0)}
                  </span>
                  <strong>{item.name}</strong>
                </span>
              </td>
              <td>{item.email}</td>
              <td>
                <span
                  className={`admin-role admin-role-${item.role.toLowerCase()}`}
                >
                  {roleLabels[item.role]}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function DashboardPage() {
  const { data, error, loading } = useAccounts("", 0, 0, 5);
  const today = new Intl.DateTimeFormat("vi-VN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Asia/Ho_Chi_Minh",
  }).format(new Date());
  return (
    <>
      <PageHeading title="Tổng quan phòng khám" description={today} />
      <section className="admin-welcome" aria-labelledby="welcome-title">
        <div>
          <h2 id="welcome-title">
            Một nơi để quản lý
            <br />
            những kết nối chăm sóc.
          </h2>
          <p>Theo dõi tài khoản và cấp quyền cho đội ngũ Medcare.</p>
          <Link to="/quan-tri/tai-khoan" className="button button-primary">
            Quản lý tài khoản <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </div>
        <ShieldCheck
          className="admin-welcome-symbol"
          size={126}
          strokeWidth={1.1}
          aria-hidden="true"
        />
      </section>
      {error ? (
        <p role="alert" className="error-note">
          {error} Hãy tải lại trang để thử lại.
        </p>
      ) : null}
      <section
        className="admin-counts"
        aria-label="Số lượng tài khoản trên máy chủ"
        aria-busy={loading}
      >
        {(
          [
            { role: "PATIENT", icon: Users },
            { role: "DOCTOR", icon: Stethoscope },
            { role: "ADMIN", icon: ShieldCheck },
          ] as const
        ).map(({ role, icon: Icon }) => (
          <Link
            to={`/quan-tri/tai-khoan?role=${role}`}
            key={role}
            className="admin-count"
          >
            <Icon size={25} aria-hidden="true" />
            <span>
              {roleLabels[role]}
              <strong>
                {loading || error ? "—" : data?.counts[role] || 0}
              </strong>
            </span>
            <ChevronRight size={17} aria-hidden="true" />
          </Link>
        ))}
      </section>
      <div className="admin-overview-grid">
        <section className="admin-panel" aria-labelledby="accounts-title">
          <div className="admin-panel-heading">
            <h2 id="accounts-title">Tài khoản Medcare</h2>
            <Link to="/quan-tri/tai-khoan" className="text-link">
              Xem tất cả <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>
          {loading ? (
            <p className="admin-empty" role="status">
              Đang tải tài khoản…
            </p>
          ) : !error && data ? (
            <AccountTable items={data.items} />
          ) : (
            <p className="admin-empty">Chưa tải được danh sách tài khoản.</p>
          )}
        </section>
        <section
          className="admin-panel admin-quick-links"
          aria-labelledby="operations-title"
        >
          <h2 id="operations-title">Công việc quản trị</h2>
          <Link to="/quan-tri/tai-khoan">
            <UserRound size={21} aria-hidden="true" />
            <span>
              <strong>Cấp tài khoản bác sĩ</strong>
              <small>Thêm nhân sự vào hệ thống</small>
            </span>
            <ArrowRight size={17} aria-hidden="true" />
          </Link>
          <Link to="/quan-tri/lich-hen">
            <CalendarDays size={21} aria-hidden="true" />
            <span>
              <strong>Quản lý lịch hẹn</strong>
              <small>Xem và xác nhận yêu cầu đặt lịch</small>
            </span>
            <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </section>
      </div>
    </>
  );
}

export function AccountsPage() {
  const [params, setParams] = useSearchParams();
  const role = ["PATIENT", "DOCTOR", "ADMIN"].includes(params.get("role") || "")
    ? params.get("role")!
    : "";
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const { data, error, loading } = useAccounts(role, offset, revision);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState("");
  const [notice, setNotice] = useState("");
  const firstInput = useRef<HTMLInputElement>(null);
  const locked = useRef(false);
  useEffect(() => {
    if (open) firstInput.current?.focus();
  }, [open]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (locked.current) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    locked.current = true;
    setBusy(true);
    setFormError("");
    setNotice("");
    try {
      const account = await api<Account>("/auth/accounts", {
        name: String(values.get("name") || "").trim(),
        email: String(values.get("email") || "").trim(),
        password: String(values.get("password") || ""),
        role: String(values.get("role")),
      });
      form.reset();
      setOpen(false);
      setOffset(0);
      setParams({});
      setRevision((value) => value + 1);
      setNotice(
        `Đã tạo tài khoản ${roleLabels[account.role].toLowerCase()} cho ${account.name}.`,
      );
    } catch (cause) {
      setFormError((cause as Error).message);
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeading
        title="Tài khoản & quyền truy cập"
        description="Quản lý người dùng và cấp tài khoản cho đội ngũ bác sĩ."
      >
        <button
          className="button button-primary"
          type="button"
          aria-expanded={open}
          aria-controls="create-account"
          onClick={() => {
            setOpen(!open);
            setFormError("");
          }}
          disabled={busy}
        >
          <Plus size={18} aria-hidden="true" />
          Tạo tài khoản
        </button>
      </PageHeading>
      {open ? (
        <section
          id="create-account"
          className="admin-panel admin-create"
          aria-labelledby="create-title"
        >
          <div className="admin-panel-heading">
            <h2 id="create-title">Cấp tài khoản mới</h2>
            <button
              className="admin-icon-button"
              type="button"
              onClick={() => setOpen(false)}
              disabled={busy}
              aria-label="Đóng tạo tài khoản"
            >
              <X size={20} aria-hidden="true" />
            </button>
          </div>
          <p>Tài khoản mới dùng trang đăng nhập chung của Medcare.</p>
          <form onSubmit={submit} aria-busy={busy}>
            <fieldset disabled={busy} className="admin-create-fields">
              <label>
                Họ và tên
                <input
                  ref={firstInput}
                  name="name"
                  autoComplete="off"
                  maxLength={100}
                  required
                  placeholder="Nguyễn Văn An…"
                />
              </label>
              <label>
                Email
                <input
                  name="email"
                  type="email"
                  autoComplete="off"
                  maxLength={254}
                  required
                  placeholder="bacsi@example.com…"
                  spellCheck={false}
                />
              </label>
              <label>
                Vai trò
                <select name="role" defaultValue="DOCTOR">
                  <option value="DOCTOR">Bác sĩ</option>
                  <option value="PATIENT">Người dùng</option>
                </select>
              </label>
              <label>
                Mật khẩu ban đầu
                <input
                  name="password"
                  type="password"
                  autoComplete="new-password"
                  minLength={10}
                  maxLength={128}
                  required
                  placeholder="Ít nhất 10 ký tự…"
                />
              </label>
            </fieldset>
            {formError ? (
              <p role="alert" className="error-note">
                {formError}
              </p>
            ) : null}
            <div className="admin-create-actions">
              <span>
                Gửi thông tin đăng nhập cho chủ tài khoản qua kênh riêng.
              </span>
              <button
                type="submit"
                className="button button-primary"
                disabled={busy}
              >
                {busy ? "Đang tạo…" : "Lưu tài khoản"}
              </button>
            </div>
          </form>
        </section>
      ) : null}
      <p className="admin-notice" role="status">
        {notice}
      </p>
      <section className="admin-panel" aria-label="Quản lý danh sách tài khoản">
        <div className="admin-toolbar">
          <label>
            Lọc vai trò
            <select
              value={role}
              onChange={(event) => {
                setParams(
                  event.target.value ? { role: event.target.value } : {},
                );
                setOffset(0);
              }}
            >
              <option value="">Tất cả vai trò</option>
              {Object.entries(roleLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <span>
            {loading || error
              ? "Đang tải danh sách"
              : `${data?.total || 0} tài khoản`}
          </span>
        </div>
        {loading ? (
          <p className="admin-empty" role="status">
            Đang tải tài khoản…
          </p>
        ) : error ? (
          <p role="alert" className="error-note">
            {error}{" "}
            <button
              className="text-link"
              onClick={() => setRevision((value) => value + 1)}
            >
              Thử lại
            </button>
          </p>
        ) : data?.items.length ? (
          <AccountTable items={data.items} />
        ) : (
          <p className="admin-empty">Chưa có tài khoản phù hợp với bộ lọc.</p>
        )}
        <div className="admin-pagination">
          <span>
            {!loading && !error && data?.total
              ? `${offset + 1}–${Math.min(offset + 20, data.total)} / ${data.total}`
              : "—"}
          </span>
          <div>
            <button
              aria-label="Trang trước"
              disabled={loading || offset === 0}
              onClick={() => setOffset((value) => Math.max(0, value - 20))}
            >
              <ChevronLeft size={18} aria-hidden="true" />
            </button>
            <button
              aria-label="Trang sau"
              disabled={loading || !!error || offset + 20 >= (data?.total || 0)}
              onClick={() => setOffset((value) => value + 20)}
            >
              <ChevronRight size={18} aria-hidden="true" />
            </button>
          </div>
        </div>
      </section>
    </>
  );
}
