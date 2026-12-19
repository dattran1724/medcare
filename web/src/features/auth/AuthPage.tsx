import { useId, useRef, useState, type FormEvent } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Eye,
  EyeOff,
  FileHeart,
  HeartHandshake,
  LoaderCircle,
  ShieldCheck,
} from "lucide-react";
import {
  profileCompletionPath,
  safePatientDestination,
  useAuth,
} from "./AuthProvider";

function PasswordInput({
  label,
  name,
  autoComplete,
}: {
  label: string;
  name: string;
  autoComplete: "current-password" | "new-password";
}) {
  const [visible, setVisible] = useState(false);
  const id = useId();
  return (
    <div className="auth-field">
      <label htmlFor={id}>{label}</label>
      <div className="password-input">
        <input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          autoComplete={autoComplete}
          minLength={autoComplete === "new-password" ? 10 : 1}
          maxLength={128}
          required
          placeholder={
            autoComplete === "new-password"
              ? "Ít nhất 10 ký tự…"
              : "Nhập mật khẩu của bạn…"
          }
        />
        <button
          type="button"
          aria-label={
            visible
              ? `Ẩn ${label.toLowerCase()}`
              : `Hiện ${label.toLowerCase()}`
          }
          aria-pressed={visible}
          onClick={() => setVisible(!visible)}
        >
          {visible ? (
            <EyeOff size={19} aria-hidden="true" />
          ) : (
            <Eye size={19} aria-hidden="true" />
          )}
        </button>
      </div>
    </div>
  );
}

export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const auth = useAuth();
  const [params] = useSearchParams();
  const isRegister = mode === "register";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const errorRef = useRef<HTMLParagraphElement>(null);
  const lock = useRef(false);
  const safeNext = safePatientDestination(params.get("next"));
  const destination =
    auth.user?.role === "ADMIN"
      ? "/quan-tri"
      : auth.user?.role === "DOCTOR"
        ? "/khong-gian-bac-si"
        : auth.requiresProfileCompletion
          ? profileCompletionPath(safeNext)
          : safeNext || "/ho-so";
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (lock.current) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    const password = String(values.get("password") || "");
    if (isRegister && password !== values.get("confirmPassword")) {
      setError("Mật khẩu nhập lại chưa khớp.");
      form.querySelector<HTMLInputElement>('[name="confirmPassword"]')?.focus();
      return;
    }
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      const credentials = {
        email: String(values.get("email") || "").trim(),
        password,
      };
      if (isRegister)
        await auth.register({
          ...credentials,
          name: String(values.get("name") || "").trim(),
        });
      else await auth.login(credentials);
    } catch (cause) {
      setError((cause as Error).message);
      requestAnimationFrame(() => errorRef.current?.focus());
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  if (auth.loading)
    return (
      <div className="route-loading" role="status">
        Đang kiểm tra phiên đăng nhập…
      </div>
    );
  if (auth.user) return <Navigate to={destination} replace />;
  const switchParams = safeNext
    ? `?${new URLSearchParams({ next: safeNext })}`
    : "";
  return (
    <section className="auth-page">
      <div className="container auth-layout">
        <aside className="auth-story">
          <Link className="back-link" to="/">
            <ArrowLeft size={16} aria-hidden="true" /> Về trang chủ
          </Link>
          <div className="auth-story-copy">
            <span className="auth-story-icon">
              <HeartHandshake size={31} strokeWidth={1.6} aria-hidden="true" />
            </span>
            <h2>{"Sức khỏe của bạn,\nđược quan tâm hơn."}</h2>
            <p>
              Bắt đầu hành trình chăm sóc chủ động với hồ sơ cá nhân, lịch hẹn
              và trợ lý sức khỏe Medcare.
            </p>
            <ul className="auth-benefits">
              {[
                "Lưu giữ thông tin sức khỏe cá nhân",
                "Chủ động đặt và theo dõi lịch hẹn",
                "Trao đổi cùng trợ lý sức khỏe AI",
              ].map((text) => (
                <li key={text}>
                  <Check size={17} aria-hidden="true" />
                  {text}
                </li>
              ))}
            </ul>
          </div>
          <div className="auth-story-footer">
            <FileHeart size={20} aria-hidden="true" />
            <span>Chăm sóc bắt đầu từ một kết nối.</span>
          </div>
        </aside>
        <div className="auth-form-panel">
          <div className="auth-form-title">
            <h1>
              {isRegister ? "Tạo tài khoản Medcare" : "Chào mừng bạn trở lại"}
            </h1>
            <p>
              {isRegister
                ? "Một tài khoản để bắt đầu hành trình chăm sóc sức khỏe."
                : "Đăng nhập để tiếp tục hành trình sức khỏe của bạn."}
            </p>
          </div>
          <form onSubmit={submit} aria-busy={busy}>
            <fieldset className="auth-fields" disabled={busy}>
              {isRegister ? (
                <label className="auth-field">
                  Họ và tên
                  <input
                    name="name"
                    autoComplete="name"
                    required
                    maxLength={100}
                    placeholder="Nguyễn Văn An…"
                  />
                </label>
              ) : null}
              <label className="auth-field">
                Email
                <input
                  name="email"
                  type="email"
                  autoComplete="email"
                  spellCheck={false}
                  required
                  maxLength={254}
                  placeholder="ban@example.com…"
                />
              </label>
              <PasswordInput
                label="Mật khẩu"
                name="password"
                autoComplete={isRegister ? "new-password" : "current-password"}
              />
              {isRegister ? (
                <PasswordInput
                  label="Nhập lại mật khẩu"
                  name="confirmPassword"
                  autoComplete="new-password"
                />
              ) : null}
            </fieldset>
            {error ? (
              <p
                className="error-note auth-error"
                role="alert"
                tabIndex={-1}
                ref={errorRef}
              >
                {error}
              </p>
            ) : null}
            {auth.error && !error ? (
              <p className="auth-connection-note" role="status">
                Chưa kết nối được phiên tài khoản. Kiểm tra FastAPI đang chạy
                rồi đăng nhập lại.
              </p>
            ) : null}
            <button
              className="button button-primary auth-submit"
              type="submit"
              disabled={busy}
            >
              {busy ? (
                <>
                  <LoaderCircle size={18} className="spin" aria-hidden="true" />
                  Đang xử lý…
                </>
              ) : (
                <>
                  {isRegister ? "Tạo tài khoản" : "Đăng nhập"}
                  <ArrowRight size={17} aria-hidden="true" />
                </>
              )}
            </button>
            <p className="auth-switch">
              {isRegister ? "Đã có tài khoản?" : "Bạn chưa có tài khoản?"}{" "}
              <Link
                to={`/${isRegister ? "dang-nhap" : "dang-ky"}${switchParams}`}
              >
                {isRegister ? "Đăng nhập" : "Đăng ký ngay"}
              </Link>
            </p>
            <div className="auth-security-note">
              <ShieldCheck size={16} aria-hidden="true" />
              <span>Phiên đăng nhập được quản lý bởi máy chủ.</span>
            </div>
          </form>
        </div>
      </div>
    </section>
  );
}
