import { Link } from "react-router-dom";

export type HealthInformation = {
  name: string;
  birth_date: string | null;
  sex: "female" | "male" | "other" | null;
  conditions: string;
  allergies: string;
  medications: string;
};

type Source = {
  chunk_id: string;
  source: string;
  pages: number[];
  heading_path: string[];
};
type Fact = {
  key: string;
  value: unknown;
  status: string;
  message_id: string;
  author: "USER" | "DOCTOR";
  recorded_at: string;
};

export type HealthVisit = {
  conversation_id: string;
  case_id: string;
  complaint: string | null;
  workflow_status: string;
  activity_at: string | null;
  facts: Fact[];
  assessment: { text: string; recorded_at: string; sources: Source[] } | null;
  doctor_review: { confirmed_at: string; excerpt: string | null } | null;
};

const workflow = new Map([
  ["COLLECTING", "Đang thu thập thông tin"],
  ["WAITING_AGENT_2", "Chờ đánh giá"],
  ["WAITING_DOCTOR", "Chờ bác sĩ"],
  ["CONSULTING", "Đang trao đổi với bác sĩ"],
  ["COMPLETED", "Đã hoàn tất"],
]);
const factStatus = new Map([
  ["PRESENT", "Đã ghi nhận"],
  ["ABSENT", "Được báo là không có"],
  ["UNCERTAIN", "Chưa chắc chắn"],
  ["UNKNOWN", "Chưa rõ"],
]);
const timestamp = new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "Asia/Ho_Chi_Minh",
});
const labels: Record<string, string> = {
  age: "Tuổi",
  sex: "Giới tính",
  pregnancy_status: "Tình trạng mang thai",
  chief_complaint: "Triệu chứng chính",
  onset: "Khởi phát",
  duration: "Thời gian kéo dài",
  course: "Diễn tiến",
  location: "Vị trí",
  character: "Tính chất",
  severity: "Mức độ",
  associated_symptoms: "Triệu chứng kèm theo",
  aggravating_factors: "Yếu tố làm nặng",
  relieving_factors: "Yếu tố làm giảm",
  conditions: "Bệnh nền",
  allergies: "Dị ứng",
  current_medications: "Thuốc đang dùng",
};

export default function HealthHistory({
  visits,
  patient = false,
}: {
  visits: HealthVisit[];
  patient?: boolean;
}) {
  if (!visits.length)
    return <p className="muted">Chưa có thông tin tư vấn để hiển thị.</p>;
  return (
    <div className="health-visits">
      {visits.map((visit) => (
        <details key={visit.conversation_id + "/" + visit.case_id}>
          <summary>
            <strong>{visit.complaint || "Hội thoại sức khỏe"}</strong>
            <span>
              {workflow.get(visit.workflow_status)}
              {visit.activity_at &&
                ` · ${timestamp.format(new Date(visit.activity_at))}`}
            </span>
          </summary>
          {visit.assessment && (
            <>
              <h3>Đánh giá của AI</h3>
              <p className="health-text">{visit.assessment.text}</p>
              {visit.assessment.sources.length > 0 && (
                <ul
                  className="health-sources"
                  aria-label="Nguồn tham khảo của AI"
                >
                  {visit.assessment.sources.map((source) => (
                    <li key={source.chunk_id}>
                      {source.source}
                      {source.pages.length > 0 &&
                        ` · Trang ${source.pages.join(", ")}`}
                      {source.heading_path.length > 0 &&
                        ` · ${source.heading_path.join(" / ")}`}
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
          {visit.doctor_review && (
            <>
              <h3>Bác sĩ đã xác nhận bàn giao</h3>
              <p className="muted">
                {timestamp.format(new Date(visit.doctor_review.confirmed_at))}
              </p>
              {visit.doctor_review.excerpt && (
                <p className="health-text">
                  Trích tin nhắn bác sĩ — {visit.doctor_review.excerpt}
                </p>
              )}
            </>
          )}
          {visit.facts.length > 0 && (
            <>
              <h3>Thông tin ghi nhận từ hội thoại</h3>
              <ul className="health-sources">
                {visit.facts.map((fact, index) => (
                  <li key={fact.message_id + "/" + index}>
                    <strong>{labels[fact.key] ?? fact.key}</strong>
                    {" · "}
                    {factStatus.get(fact.status) ?? fact.status}
                    {fact.value !== null && (
                      <>
                        {" "}
                        ·{" "}
                        {typeof fact.value === "object"
                          ? JSON.stringify(fact.value)
                          : String(fact.value)}
                      </>
                    )}
                    <span className="muted">
                      {" · "}
                      {fact.author === "DOCTOR"
                        ? "Tin nhắn bác sĩ"
                        : "Người dùng cung cấp"}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
          {patient && (
            <Link
              to={`/tu-van?${new URLSearchParams({ id: visit.conversation_id })}`}
            >
              Mở hội thoại
            </Link>
          )}
        </details>
      ))}
    </div>
  );
}
