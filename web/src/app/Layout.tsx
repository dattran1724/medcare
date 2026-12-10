import { useState } from "react";
import {
  CalendarDays,
  ChevronDown,
  Clock3,
  MapPin,
  Menu,
  MessageCircle,
  Phone,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { Logo } from "../components/ui";

const navigation = [
  { to: "/", title: "Trang chủ" },
  { to: "/chuyen-khoa", title: "Chuyên khoa" },
  { to: "/bac-si", title: "Đội ngũ bác sĩ" },
  { to: "/cam-nang", title: "Cẩm nang sức khỏe" },
];
export default function Layout() {
  const [menuOpen, setMenuOpen] = useState(false);
  return (
    <>
      <a className="skip-link" href="#main">
        Đến nội dung chính
      </a>
      <div className="utility-bar">
        <div className="container utility-inner">
          <span>
            <MapPin size={13} aria-hidden="true" /> Phòng khám MedCare · Dự án
            tốt nghiệp
          </span>
          <span>
            <Clock3 size={13} aria-hidden="true" /> Thứ 2 – Thứ 7, 7:30 – 17:00
          </span>
          <Link to="/khong-gian-bac-si">
            Không gian bác sĩ <span aria-hidden="true">↗</span>
          </Link>
        </div>
      </div>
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
            <Link className="account-link" to="/ho-so">
              Hồ sơ của bạn
              <ChevronDown size={14} aria-hidden="true" />
            </Link>
            <Link className="button button-primary button-small" to="/dat-lich">
              <CalendarDays size={16} aria-hidden="true" /> Đặt lịch khám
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
        <Outlet />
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
            <p>
              <Clock3 size={15} aria-hidden="true" /> 7:30 – 17:00, Thứ 2 – Thứ
              7
            </p>
            <p>
              <Phone size={15} aria-hidden="true" /> Liên hệ qua lịch hẹn trong
              web
            </p>
            <Link to="/cam-nang">Cẩm nang sức khỏe</Link>
          </div>
        </div>
        <div className="container footer-bottom">
          <span>© {new Date().getFullYear()} MedCare. Đồ án tốt nghiệp.</span>
          <span>Phòng khám, bác sĩ và dịch vụ là dữ liệu minh họa.</span>
        </div>
      </footer>
      <Link
        className="floating-chat"
        to="/tu-van"
        aria-label="Tư vấn cùng MedCare"
      >
        <MessageCircle size={21} aria-hidden="true" />
        <span>Tư vấn cùng MedCare</span>
      </Link>
    </>
  );
}
