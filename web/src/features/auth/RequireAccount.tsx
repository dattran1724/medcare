import { useEffect, useState, type ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { api } from "../../lib/api-client";
import {
  profileCompletionPath,
  safePatientDestination,
  useAuth,
  type Account,
  type Role,
} from "./AuthProvider";

export default function RequireAccount({
  role,
  children,
}: {
  role?: Role;
  children: ReactNode;
}) {
  const { user, loading, logout, requiresProfileCompletion } = useAuth();
  const location = useLocation();
  const [verified, setVerified] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!role || role === "PATIENT" || user?.role !== role) return;
    const controller = new AbortController();
    api<Account>(
      role === "ADMIN" ? "/auth/admin-access" : "/auth/doctor-access",
      undefined,
      controller.signal,
    )
      .then(() => {
        if (!controller.signal.aborted) setVerified(true);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError((cause as Error).message);
      });
    return () => controller.abort();
  }, [role, user?.id, user?.role]);
  if (loading)
    return (
      <div className="route-loading" role="status">
        Đang kiểm tra phiên đăng nhập…
      </div>
    );
  if (!user)
    return (
      <Navigate
        to={`/dang-nhap?${new URLSearchParams({ next: location.pathname + location.search })}`}
        replace
      />
    );
  if ((role && user.role !== role) || error)
    return (
      <div className="container page">
        <div className="panel access-notice">
          <ShieldCheck size={38} aria-hidden="true" />
          <h1>
            {role === "ADMIN"
              ? "Trang dành cho quản trị viên"
              : role === "DOCTOR"
                ? "Trang dành cho tài khoản bác sĩ"
                : "Trang dành cho người dùng"}
          </h1>
          <p role="alert">
            {error ||
              "Tài khoản hiện tại của bạn không có quyền truy cập khu vực này."}
          </p>
          <div className="button-row">
            <Link className="button button-outline" to="/">
              Về trang chủ
            </Link>
            <button
              className="button button-primary"
              onClick={() => {
                void logout().catch((cause) =>
                  setError((cause as Error).message),
                );
              }}
            >
              Đăng xuất tài khoản hiện tại
            </button>
          </div>
        </div>
      </div>
    );
  if (role && role !== "PATIENT" && !verified)
    return (
      <div className="route-loading" role="status">
        Đang xác nhận quyền truy cập…
      </div>
    );
  if (
    role === "PATIENT" &&
    requiresProfileCompletion &&
    location.pathname !== "/ho-so"
  ) {
    const next = safePatientDestination(location.pathname + location.search);
    return <Navigate to={profileCompletionPath(next)} replace />;
  }
  return children;
}
