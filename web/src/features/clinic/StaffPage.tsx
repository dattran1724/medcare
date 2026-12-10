import { useState } from "react";
import { CalendarDays, Check, ClipboardList, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { DemoNote, PageHeading } from "../../components/ui";
import { dateLabel } from "../../lib/api-client";
import { getAppointments, saveAppointments } from "../appointments/store";
import { statusLabels } from "../appointments/AppointmentsPage";
import { specialties } from "./data";

export default function StaffPage() {
  const [appointments, setAppointments] = useState(getAppointments);
  const [notice, setNotice] = useState("");
  function confirm(id: string) {
    const next = appointments.map((item) =>
      item.id === id ? { ...item, status: "CONFIRMED" as const } : item,
    );
    try {
      saveAppointments(next);
      setAppointments(next);
      setNotice("Đã xác nhận lịch hẹn trong phiên demo.");
    } catch (error) {
      setNotice((error as Error).message);
    }
  }
  return (
    <div className="container page">
      <PageHeading
        title="Không gian bác sĩ"
        description="Tổng quan lịch hẹn và công việc tiếp nhận người bệnh."
      />
      <DemoNote>
        Giao diện demo công khai, chưa có xác thực hoặc phân quyền bác sĩ. Không
        sử dụng dữ liệu người bệnh thật.
      </DemoNote>
      <div className="staff-stats">
        {[
          {
            icon: CalendarDays,
            title: "Lịch hẹn trong phiên",
            count: appointments.length,
          },
          {
            icon: ClipboardList,
            title: "Chờ xác nhận",
            count: appointments.filter((item) => item.status === "PENDING")
              .length,
          },
          {
            icon: Users,
            title: "Đã xác nhận",
            count: appointments.filter((item) => item.status === "CONFIRMED")
              .length,
          },
        ].map(({ icon: Icon, title, count }) => (
          <div className="panel stat-item" key={title}>
            <Icon size={25} aria-hidden="true" />
            <div>
              <span>{title}</span>
              <strong>{count}</strong>
            </div>
          </div>
        ))}
      </div>
      <div className="panel staff-table">
        <h2>Lịch hẹn cần tiếp nhận</h2>
        {appointments.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Người khám</th>
                  <th>Chuyên khoa</th>
                  <th>Thời gian</th>
                  <th>Trạng thái</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {appointments.toReversed().map((item) => (
                  <tr key={item.id}>
                    <td>
                      <strong>{item.name}</strong>
                      <small>{item.phone}</small>
                    </td>
                    <td>
                      {specialties.find((s) => s.id === item.specialty)?.name}
                    </td>
                    <td>
                      {dateLabel(item.date)}
                      <small>{item.time}</small>
                    </td>
                    <td>
                      <span
                        className={`badge status-${item.status.toLowerCase()}`}
                      >
                        {statusLabels[item.status]}
                      </span>
                    </td>
                    <td>
                      {item.status === "PENDING" ? (
                        <button
                          className="button button-outline button-small"
                          onClick={() => confirm(item.id)}
                        >
                          <Check size={15} aria-hidden="true" /> Xác nhận demo
                        </button>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="empty-state">
            Chưa có lịch hẹn trong phiên.{" "}
            <Link to="/dat-lich" className="text-link">
              Tạo lịch hẹn demo
            </Link>
          </p>
        )}
        <p role="status">{notice}</p>
      </div>
      <div className="panel integration-note">
        <h2>Tiếp nhận tư vấn AI → bác sĩ</h2>
        <p>
          Phần này cần API hàng đợi, xác thực bác sĩ, gửi tin nhắn và xác nhận
          bàn giao. Backend hiện chưa công bố các endpoint đó.
        </p>
        <p>
          Khi được kết nối, bác sĩ sẽ xem tóm tắt, nhận ca, trò chuyện và xác
          nhận nội dung trước khi trả về AI.
        </p>
      </div>
    </div>
  );
}
