import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  CalendarDays,
  LayoutDashboard,
  LogOut,
  MessagesSquare,
  ShieldCheck,
  Stethoscope,
  Users,
} from "lucide-react";
import { Logo } from "../../components/ui";
import { useAuth } from "../auth/AuthProvider";
import "./admin.css";

const navigation = [
  { to: "/quan-tri", label: "Tổng quan", icon: LayoutDashboard },
  { to: "/quan-tri/tai-khoan", label: "Tài khoản", icon: Users },
  { to: "/quan-tri/hoi-thoai", label: "Hội thoại", icon: MessagesSquare },
  { to: "/quan-tri/lich-hen", label: "Lịch hẹn", icon: CalendarDays },
  { to: "/quan-tri/danh-muc", label: "Danh mục phòng khám", icon: Stethoscope },
  { to: "/quan-tri/mo-hinh-ml", label: "Mô hình ML", icon: Activity },
];

export default function AdminLayout() {
  const { user, logout } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function signOut() {
    setBusy(true);
    try {
      await logout();
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="admin-shell">
      <a className="skip-link" href="#admin-main">
        Đến nội dung chính
      </a>
      <aside className="admin-sidebar">
        <Logo />
        <div className="admin-workspace-label">
          <ShieldCheck size={17} aria-hidden="true" /> Quản trị phòng khám
        </div>
        <nav aria-label="Điều hướng quản trị">
          {navigation.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/quan-tri"}>
              <Icon size={19} aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="admin-sidebar-bottom">
          <p>
            Medcare
            <br />
            <span>Không gian điều hành</span>
          </p>
          <Link to="/">
            Xem website <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        </div>
      </aside>
      <div className="admin-workspace">
        <header className="admin-topbar">
          <span className="admin-topbar-title">Medcare / Quản trị</span>
          <div className="admin-identity">
            <span className="admin-avatar" aria-hidden="true">
              {user?.name.trim().charAt(0)}
            </span>
            <div>
              <strong>{user?.name}</strong>
              <small>Quản trị viên</small>
            </div>
            <button
              type="button"
              onClick={signOut}
              disabled={busy}
              aria-label={busy ? "Đang đăng xuất" : "Đăng xuất"}
              title="Đăng xuất"
            >
              <LogOut size={19} aria-hidden="true" />
            </button>
          </div>
        </header>
        <main id="admin-main" className="admin-main" tabIndex={-1}>
          {error ? (
            <p role="alert" className="error-note">
              {error}
            </p>
          ) : null}
          <Outlet />
        </main>
        <footer className="admin-footer">
          Medcare · Đồ án tốt nghiệp{" "}
          <span>Quyền truy cập được kiểm tra tại máy chủ</span>
        </footer>
      </div>
    </div>
  );
}
