import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { CalendarDays, FileHeart, Save, UserRound } from "lucide-react";
import { PageHeading } from "../../components/ui";
import { api, ApiError } from "../../lib/api-client";
import { safePatientDestination, useAuth } from "../auth/AuthProvider";
import HealthHistory, {
  type HealthInformation,
  type HealthVisit,
} from "./HealthHistory";

type Profile = HealthInformation & {
  phone: string;
  email: string;
  revision: number;
};
type History = { visits: HealthVisit[]; total_conversations: number };
const pageSize = 10;

export default function ProfilePage() {
  const { user, requiresProfileCompletion, completeProfile } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = safePatientDestination(params.get("next"));
  const [profile, setProfile] = useState<Profile>();
  const [history, setHistory] = useState<History>();
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [saving, setSaving] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [historyError, setHistoryError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    setProfileError("");
    setNotice("");
    api<Profile>("/health-profile", undefined, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setProfile(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setProfileError("Chưa tải được hồ sơ.");
      });
    return () => controller.abort();
  }, [user?.id, reload]);

  useEffect(() => {
    if (requiresProfileCompletion) return;
    const controller = new AbortController();
    setHistory(undefined);
    setHistoryError("");
    api<History>(
      `/health-profile/history?offset=${offset}&limit=${pageSize}`,
      undefined,
      controller.signal,
    )
      .then((value) => {
        if (!controller.signal.aborted) setHistory(value);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setHistoryError("Chưa tải được lịch sử tư vấn.");
      });
    return () => controller.abort();
  }, [user?.id, offset, reload, requiresProfileCompletion]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile || saving) return;
    const data = Object.fromEntries(new FormData(event.currentTarget));
    if (!String(data.phone ?? "").trim()) {
      setProfileError("Vui lòng nhập số điện thoại.");
      return;
    }
    setSaving(true);
    setProfileError("");
    setNotice("");
    try {
      const saved = await api<Profile>(
        "/health-profile",
        {
          conditions: profile.conditions,
          allergies: profile.allergies,
          medications: profile.medications,
          ...data,
          birth_date: data.birth_date || null,
          sex: data.sex || null,
          revision: profile.revision,
        },
        undefined,
        "PUT",
      );
      setProfile(saved);
      setNotice("Đã lưu hồ sơ sức khỏe.");
      if (
        requiresProfileCompletion &&
        saved.name.trim() &&
        saved.birth_date &&
        saved.phone.trim() &&
        saved.sex
      ) {
        completeProfile();
        if (next && !next.startsWith("/ho-so"))
          navigate(next, { replace: true });
      }
    } catch (error) {
      setProfileError(
        error instanceof ApiError && error.status === 409
          ? "Hồ sơ đã thay đổi ở nơi khác. Tải lại để xem bản mới nhất."
          : "Chưa lưu được hồ sơ. Kiểm tra lại thông tin và thử lại.",
      );
    } finally {
      setSaving(false);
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
          <h2>{profile?.name || user?.name}</h2>
          <p>{profile?.email || user?.email}</p>
          {!requiresProfileCompletion && (
            <nav aria-label="Tiện ích cá nhân">
              <Link to="/lich-hen">
                <CalendarDays size={18} aria-hidden="true" /> Lịch hẹn của tôi
              </Link>
              <Link to="/tu-van">
                <FileHeart size={18} aria-hidden="true" /> Hội thoại sức khỏe
              </Link>
            </nav>
          )}
        </aside>
        <div className="profile-content">
          {profileError && (
            <div className="panel profile-form">
              <p role="alert">{profileError}</p>
              <button
                type="button"
                className="button button-outline"
                onClick={() => setReload((v) => v + 1)}
              >
                Tải lại hồ sơ
              </button>
            </div>
          )}
          {!profile && !profileError && <p role="status">Đang tải hồ sơ…</p>}
          {profile && (
            <form
              className="panel profile-form"
              key={profile.revision}
              onSubmit={save}
            >
              <h2>Thông tin cá nhân</h2>
              {requiresProfileCompletion && (
                <p className="profile-onboarding-note">
                  Hoàn tất họ tên, ngày sinh, số điện thoại và giới tính để tiếp
                  tục. Email được lấy từ tài khoản của bạn.
                </p>
              )}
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
                    name="birth_date"
                    type="date"
                    required
                    max={new Date().toLocaleDateString("sv-SE")}
                    defaultValue={profile.birth_date || ""}
                  />
                </label>
                <label>
                  Số điện thoại
                  <input
                    name="phone"
                    type="tel"
                    required
                    autoComplete="tel"
                    defaultValue={profile.phone}
                    maxLength={25}
                  />
                </label>
                <label>
                  Email
                  <input type="email" value={profile.email} readOnly />
                </label>
                <label>
                  Giới tính
                  <select name="sex" required defaultValue={profile.sex || ""}>
                    <option value="">Chọn giới tính</option>
                    <option value="female">Nữ</option>
                    <option value="male">Nam</option>
                    <option value="other">Khác</option>
                  </select>
                </label>
              </div>
              {!requiresProfileCompletion && (
                <>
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
                </>
              )}
              <button
                className="button button-primary"
                type="submit"
                disabled={saving}
              >
                <Save size={17} aria-hidden="true" />{" "}
                {saving
                  ? "Đang lưu…"
                  : requiresProfileCompletion
                    ? "Lưu và tiếp tục"
                    : "Lưu hồ sơ"}
              </button>
              <p className="save-notice" role="status">
                {notice}
              </p>
            </form>
          )}
          {!requiresProfileCompletion && (
            <section
              className="panel profile-form"
              aria-labelledby="health-history"
            >
              <h2 id="health-history">Lịch sử tư vấn</h2>
              {historyError && <p role="alert">{historyError}</p>}
              {!history && !historyError && (
                <p role="status">Đang tải lịch sử tư vấn…</p>
              )}
              {history && (
                <>
                  <HealthHistory visits={history.visits} patient />
                  {history.total_conversations > pageSize && (
                    <div className="button-row">
                      <button
                        type="button"
                        className="button button-outline"
                        disabled={offset === 0}
                        onClick={() => setOffset(offset - pageSize)}
                      >
                        Trang trước
                      </button>
                      <button
                        type="button"
                        className="button button-outline"
                        disabled={
                          offset + pageSize >= history.total_conversations
                        }
                        onClick={() => setOffset(offset + pageSize)}
                      >
                        Trang sau
                      </button>
                    </div>
                  )}
                </>
              )}
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
