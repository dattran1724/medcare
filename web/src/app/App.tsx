import { lazy, Suspense, useEffect } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import Layout from "./Layout";
import HomePage from "../features/clinic/HomePage";
import RequireAccount from "../features/auth/RequireAccount";

const ClinicPage = lazy(() => import("../features/clinic/ClinicPage"));
const BookingPage = lazy(() => import("../features/appointments/BookingPage"));
const AppointmentsPage = lazy(
  () => import("../features/appointments/AppointmentsPage"),
);
const ChatPage = lazy(() => import("../features/chatbot/ChatPage"));
const ProfilePage = lazy(() => import("../features/profile/ProfilePage"));
const DoctorWorkspace = lazy(
  () => import("../features/doctor/DoctorWorkspace"),
);
const DoctorQueue = lazy(() =>
  import("../features/doctor/DoctorWorkspace").then((module) => ({
    default: module.DoctorQueue,
  })),
);
const DoctorCase = lazy(() => import("../features/doctor/DoctorCase"));
const AssessmentPage = lazy(() => import("../features/profile/AssessmentPage"));
const ResearchAssessmentPage = lazy(() =>
  import("../features/profile/AssessmentPage").then((module) => ({
    default: module.ResearchAssessmentPage,
  })),
);
const AuthPage = lazy(() => import("../features/auth/AuthPage"));
const AdminLayout = lazy(() => import("../features/admin/AdminLayout"));
const AdminConversationsPage = lazy(
  () => import("../features/admin/AdminConversationsPage"),
);
const DashboardPage = lazy(() =>
  import("../features/admin/AdminPages").then((module) => ({
    default: module.DashboardPage,
  })),
);
const AccountsPage = lazy(() =>
  import("../features/admin/AdminPages").then((module) => ({
    default: module.AccountsPage,
  })),
);
const AdminClinicPage = lazy(() => import("../features/admin/AdminClinicPage"));
export default function App() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return (
    <Suspense
      fallback={
        <div className="route-loading" role="status">
          Đang mở trang…
        </div>
      }
    >
      <Routes>
        <Route
          path="khong-gian-bac-si"
          element={
            <RequireAccount role="DOCTOR">
              <DoctorWorkspace />
            </RequireAccount>
          }
        >
          <Route index element={<DoctorQueue />} />
          <Route
            path="dang-phu-trach"
            element={<DoctorQueue status="ACCEPTED" />}
          />
          <Route path="da-xu-ly" element={<DoctorQueue status="RESOLVED" />} />
          <Route
            path="lich-hen"
            element={<AppointmentsPage scope="doctor" />}
          />
          <Route path="ca/:conversationId/:caseId" element={<DoctorCase />} />
          <Route
            path="*"
            element={<Navigate to="/khong-gian-bac-si" replace />}
          />
        </Route>
        <Route
          path="quan-tri"
          element={
            <RequireAccount role="ADMIN">
              <AdminLayout />
            </RequireAccount>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="tai-khoan" element={<AccountsPage />} />
          <Route path="lich-hen" element={<AppointmentsPage scope="admin" />} />
          <Route path="danh-muc" element={<AdminClinicPage />} />
          <Route path="mo-hinh-ml" element={<ResearchAssessmentPage />} />
          <Route path="hoi-thoai" element={<AdminConversationsPage />} />
          <Route
            path="hoi-thoai/:conversationId"
            element={<AdminConversationsPage />}
          />
          <Route
            path="*"
            element={
              <div className="admin-empty">
                <h1>Không tìm thấy trang quản trị</h1>
                <Link className="text-link" to="/quan-tri">
                  Về tổng quan
                </Link>
              </div>
            }
          />
        </Route>
        <Route element={<Layout />}>
          <Route index element={<HomePage />} />
          <Route
            path="chuyen-khoa"
            element={<ClinicPage kind="specialties" />}
          />
          <Route
            path="chuyen-khoa/:id"
            element={<ClinicPage kind="specialty" />}
          />
          <Route path="bac-si" element={<ClinicPage kind="doctors" />} />
          <Route path="bac-si/:id" element={<ClinicPage kind="doctor" />} />
          <Route path="cam-nang" element={<ClinicPage kind="articles" />} />
          <Route path="cam-nang/:id" element={<ClinicPage kind="article" />} />
          <Route
            path="dat-lich"
            element={
              <RequireAccount role="PATIENT">
                <BookingPage />
              </RequireAccount>
            }
          />
          <Route
            path="lich-hen"
            element={
              <RequireAccount role="PATIENT">
                <AppointmentsPage />
              </RequireAccount>
            }
          />
          <Route
            path="tu-van"
            element={
              <RequireAccount role="PATIENT">
                <ChatPage />
              </RequireAccount>
            }
          />
          <Route
            path="ho-so"
            element={
              <RequireAccount role="PATIENT">
                <ProfilePage />
              </RequireAccount>
            }
          />
          <Route path="danh-gia" element={<AssessmentPage />} />
          <Route
            path="dang-nhap"
            element={<AuthPage key="login" mode="login" />}
          />
          <Route
            path="dang-ky"
            element={<AuthPage key="register" mode="register" />}
          />
          <Route
            path="*"
            element={
              <div className="container empty-state">
                <h1>Không tìm thấy trang</h1>
                <Link className="button button-primary" to="/">
                  Về trang chủ
                </Link>
              </div>
            }
          />
        </Route>
      </Routes>
    </Suspense>
  );
}
