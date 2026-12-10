import { lazy, Suspense, useEffect } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import Layout from "./Layout";
import HomePage from "../features/clinic/HomePage";

const ClinicPage = lazy(() => import("../features/clinic/ClinicPage"));
const BookingPage = lazy(() => import("../features/appointments/BookingPage"));
const AppointmentsPage = lazy(
  () => import("../features/appointments/AppointmentsPage"),
);
const ChatPage = lazy(() => import("../features/chatbot/ChatPage"));
const ProfilePage = lazy(() => import("../features/profile/ProfilePage"));
const StaffPage = lazy(() => import("../features/clinic/StaffPage"));
const AssessmentPage = lazy(() => import("../features/profile/AssessmentPage"));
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
        <Route element={<Layout />}>
          <Route index element={<HomePage />} />
          <Route
            path="chuyen-khoa"
            element={<ClinicPage kind="specialties" />}
          />
          <Route path="bac-si" element={<ClinicPage kind="doctors" />} />
          <Route path="bac-si/:id" element={<ClinicPage kind="doctor" />} />
          <Route path="cam-nang" element={<ClinicPage kind="articles" />} />
          <Route path="cam-nang/:id" element={<ClinicPage kind="article" />} />
          <Route path="dat-lich" element={<BookingPage />} />
          <Route path="lich-hen" element={<AppointmentsPage />} />
          <Route path="tu-van" element={<ChatPage />} />
          <Route path="ho-so" element={<ProfilePage />} />
          <Route path="danh-gia" element={<AssessmentPage />} />
          <Route path="khong-gian-bac-si" element={<StaffPage />} />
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
