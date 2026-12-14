import { useEffect, useRef, useState } from "react";
import {
  CalendarDays,
  ChevronDown,
  Menu,
  MessageCircle,
  LogOut,
  UserRound,
  Phone,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { Logo } from "../components/ui";
import { useAuth } from "../features/auth/AuthProvider";
import { ClinicCatalogProvider } from "../features/clinic/catalog";

const navigation = [
  { to: "/", title: "Trang chủ" },
  { to: "/chuyen-khoa", title: "Chuyên khoa" },
  { to: "/bac-si", title: "Đội ngũ bác sĩ" },
  { to: "/cam-nang", title: "Cẩm nang sức khỏe" },
];
export default function Layout() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const [loggingOut, setLoggingOut] = useState(false);
  const accountControl = useRef<HTMLDivElement>(null);
  const accountTrigger = useRef<HTMLButtonElement>(null);
  const { user, loading, logout } = useAuth();

  useEffect(() => {
    if (!accountOpen) return;
    const closeOutside = (event: PointerEvent) => {
      const control = accountControl.current;
      if (control && !event.composedPath().includes(control)) {
        setAccountOpen(false);
      }
    };
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, [accountOpen]);

  async function signOut() {
    setLoggingOut(true);
    setLogoutError("");
    try {
      await logout();
      setAccountOpen(false);
    } catch (error) {
      setLogoutError((error as Error).message);
    } finally {
      setLoggingOut(false);
    }
  }
  return (
    <>
      <a className="skip-link" href="#main">
        Đến nội dung chính
      </a>
      <header className="site-header">
        <div className="container header-inner">
          <Logo />
          <nav className="desktop-nav" aria-label="Điều hướng chính">
            {navigation.map((item) => (
              <NavLink end={item.to === "/"} key={item.to} to={item.to}>
                {item.title}
              </NavLink>
            ))}
          </nav>
          <div className="header-actions">
            <div
              className="account-control"
              ref={accountControl}
              onKeyDown={(event) => {
                if (event.key === "Escape" && accountOpen) {
                  setAccountOpen(false);
                  accountTrigger.current?.focus();
                }
              }}
            >
              {user ? (
                <>
                  <button
                    ref={accountTrigger}
                    className="account-trigger"
                    aria-label={`Mở tài khoản của ${user.name}`}
                    type="button"
                    aria-expanded={accountOpen}
                    aria-controls={accountOpen ? "account-panel" : undefined}
                    onClick={() => setAccountOpen((open) => !open)}
                  >
                    <UserRound size={17} aria-hidden="true" />
                    <span>{user.name.split(" ").at(-1)}</span>
                    <ChevronDown size={14} aria-hidden="true" />
                  </button>
                  {accountOpen ? (
                    <div className="account-panel" id="account-panel">
                      <strong>{user.name}</strong>
                      <small>
                        {user.role === "ADMIN"
                          ? "Tài khoản quản trị"
                          : user.role === "DOCTOR"
                            ? "Tài khoản bác sĩ"
                            : "Tài khoản người dùng"}
                      </small>
                      {user.role === "PATIENT" && (
                        <Link to="/ho-so" onClick={() => setAccountOpen(false)}>
                          Hồ sơ của bạn
                        </Link>
                      )}
                      <Link
                        to="/lich-hen"
                        onClick={() => setAccountOpen(false)}
                      >
                        Lịch hẹn của tôi
                      </Link>
                      {user.role === "DOCTOR" ? (
                        <Link
                          to="/khong-gian-bac-si"
                          onClick={() => setAccountOpen(false)}
                        >
                          Không gian bác sĩ
                        </Link>
                      ) : null}
                      {user.role === "ADMIN" ? (
                        <Link
                          to="/quan-tri"
                          onClick={() => setAccountOpen(false)}
                        >
                          Quản trị Medcare
                        </Link>
                      ) : null}
                      <button
                        onClick={() => void signOut()}
                        disabled={loggingOut}
                      >
                        <LogOut size={15} aria-hidden="true" />
                        {loggingOut ? "Đang đăng xuất…" : "Đăng xuất"}
                      </button>
                      {logoutError ? <p role="alert">{logoutError}</p> : null}
                    </div>
                  ) : null}
                </>
              ) : (
                <Link
                  className="account-login"
                  to="/dang-nhap"
                  aria-label="Đăng nhập tài khoản"
                >
                  <UserRound size={16} aria-hidden="true" />
                  <span>{loading ? "Tài khoản" : "Đăng nhập"}</span>
                </Link>
              )}
            </div>
            <Link
              className="button button-primary button-small header-booking"
              to="/dat-lich"
              aria-label="Đặt lịch khám"
            >
              <CalendarDays size={16} aria-hidden="true" />
              <span>Đặt lịch khám</span>
            </Link>
            <button
              className="icon-button menu-toggle"
              aria-label={menuOpen ? "Đóng menu" : "Mở menu"}
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(!menuOpen)}
            >
              {menuOpen ? <X /> : <Menu />}
            </button>
          </div>
        </div>
        {menuOpen ? (
          <nav
            className="mobile-nav container"
            aria-label="Điều hướng điện thoại"
          >
            {navigation.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMenuOpen(false)}
              >
                {item.title}
              </NavLink>
            ))}
            <Link to="/ho-so" onClick={() => setMenuOpen(false)}>
              Hồ sơ sức khỏe
            </Link>
          </nav>
        ) : null}
      </header>
      <main id="main" tabIndex={-1}>
        <ClinicCatalogProvider>
          <Outlet />
        </ClinicCatalogProvider>
      </main>
      <footer className="site-footer">
        <div className="container footer-grid">
          <div>
            <Logo />
            <p>
              Chăm sóc từ sự thấu hiểu.
              <br />
              Đồng hành cùng sức khỏe của bạn mỗi ngày.
            </p>
          </div>
          <div>
            <h3>Khám & tư vấn</h3>
            <Link to="/bac-si">Tìm bác sĩ</Link>
            <Link to="/dat-lich">Đặt lịch khám</Link>
            <Link to="/tu-van">Tư vấn sức khỏe AI</Link>
          </div>
          <div>
            <h3>Sức khỏe của bạn</h3>
            <Link to="/ho-so">Hồ sơ sức khỏe</Link>
            <Link to="/lich-hen">Lịch hẹn của tôi</Link>
            <Link to="/danh-gia">Đánh giá nguy cơ</Link>
          </div>
          <div>
            <h3>Thông tin phòng khám</h3>
            <Link to="/dat-lich">Xem khung giờ khám</Link>
            <p>
              <Phone size={15} aria-hidden="true" /> Liên hệ qua lịch hẹn trong
              web
            </p>
            <Link to="/cam-nang">Cẩm nang sức khỏe</Link>
          </div>
        </div>
        <div className="container footer-bottom">
          <span>© {new Date().getFullYear()} Medcare. Đồ án tốt nghiệp.</span>
        </div>
      </footer>
      <Link
        className="floating-chat"
        to="/tu-van"
        aria-label="Tư vấn cùng Medcare"
      >
        <MessageCircle size={21} aria-hidden="true" />
        <span>Tư vấn cùng Medcare</span>
      </Link>
    </>
  );
}
