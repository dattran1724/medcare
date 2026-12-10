import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  CalendarDays,
  FileHeart,
  HeartPulse,
  Save,
  UserRound,
} from "lucide-react";
import { DemoNote, PageHeading } from "../../components/ui";
import { readSession, writeSession } from "../../lib/storage";

type Profile = {
  name: string;
  phone: string;
  email: string;
  birthDate: string;
  sex: string;
  conditions: string;
  allergies: string;
  medications: string;
};
export default function ProfilePage() {
  const [profile, setProfile] = useState(() =>
    readSession<Partial<Profile>>("profile", {}),
  );
  const [notice, setNotice] = useState("");
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = Object.fromEntries(
      new FormData(event.currentTarget),
    ) as Profile;
    try {
      writeSession("profile", data);
      setProfile(data);
      setNotice("Đã lưu hồ sơ demo trong tab này.");
    } catch (error) {
      setNotice((error as Error).message);
    }
  }
  return (
    <div className="container page">
      <PageHeading
        title="Hồ sơ sức khỏe"
        description="Ghi nhận thông tin để bạn chủ động chuẩn bị cho những lần tư vấn."
      />
      <div className="profile-layout">
        <aside className="panel profile-summary">
          <span className="profile-avatar">
            <UserRound size={35} aria-hidden="true" />
          </span>
          <h2>{profile.name || "Hồ sơ của bạn"}</h2>
          <p>{profile.email || "Chưa cập nhật email"}</p>
          <span className="badge">Phiên trải nghiệm</span>
          <nav aria-label="Tiện ích cá nhân">
            <Link to="/lich-hen">
              <CalendarDays size={18} aria-hidden="true" /> Lịch hẹn của tôi
            </Link>
            <Link to="/tu-van">
              <FileHeart size={18} aria-hidden="true" /> Hội thoại sức khỏe
            </Link>
            <Link to="/danh-gia">
              <HeartPulse size={18} aria-hidden="true" /> Đánh giá nguy cơ
            </Link>
          </nav>
        </aside>
        <form className="panel profile-form" onSubmit={save}>
          <h2>Thông tin cá nhân</h2>
          <div className="form-grid">
            <label>
              Họ và tên
              <input
                name="name"
                autoComplete="name"
                defaultValue={profile.name}
                required
                maxLength={100}
              />
            </label>
            <label>
              Ngày sinh
              <input
                name="birthDate"
                type="date"
                max={new Date().toLocaleDateString("sv-SE")}
                defaultValue={profile.birthDate}
              />
            </label>
            <label>
              Số điện thoại
              <input
                name="phone"
                type="tel"
                autoComplete="tel"
                defaultValue={profile.phone}
                maxLength={15}
              />
            </label>
            <label>
              Email
              <input
                name="email"
                type="email"
                autoComplete="email"
                defaultValue={profile.email}
              />
            </label>
            <label>
              Giới tính
              <select name="sex" defaultValue={profile.sex || ""}>
                <option value="">Chưa cung cấp</option>
                <option value="female">Nữ</option>
                <option value="male">Nam</option>
                <option value="other">Khác</option>
              </select>
            </label>
          </div>
          <h2>Thông tin sức khỏe tự khai</h2>
          <label>
            Bệnh đã được chẩn đoán
            <textarea
              name="conditions"
              defaultValue={profile.conditions}
              rows={2}
              placeholder="Ghi tên bệnh nếu đã được bác sĩ chẩn đoán…"
              maxLength={2000}
            />
          </label>
          <label>
            Dị ứng đã biết
            <textarea
              name="allergies"
              defaultValue={profile.allergies}
              rows={2}
              placeholder="Thuốc, thực phẩm hoặc tác nhân đã biết…"
              maxLength={2000}
            />
          </label>
          <label>
            Thuốc đang dùng
            <textarea
              name="medications"
              defaultValue={profile.medications}
              rows={2}
              placeholder="Tên thuốc và thông tin trên đơn của bác sĩ…"
              maxLength={2000}
            />
          </label>
          <button className="button button-primary" type="submit">
            <Save size={17} aria-hidden="true" /> Lưu hồ sơ demo
          </button>
          <p className="save-notice" role="status">
            {notice}
          </p>
          <DemoNote>
            Hồ sơ chỉ lưu trong tab trình duyệt, chưa đồng bộ MongoDB và chưa tự
            đưa vào clinical state của chatbot. Chỉ dùng thông tin giả để trải
            nghiệm.
          </DemoNote>
        </form>
      </div>
    </div>
  );
}
