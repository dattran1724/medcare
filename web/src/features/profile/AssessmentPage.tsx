import {
  Activity,
  ArrowUpRight,
  HeartPulse,
  MessageCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import { PageHeading } from "../../components/ui";
export default function AssessmentPage() {
  return (
    <div className="container page">
      <PageHeading
        title="Đánh giá nguy cơ sức khỏe"
        description="Một góc nhìn bổ sung để chủ động trao đổi về sức khỏe."
      />
      <div className="assessment-banner">
        <HeartPulse size={45} strokeWidth={1.5} aria-hidden="true" />
        <div>
          <h2>Hiểu chỉ số. Theo dõi thay đổi.</h2>
          <p>
            Công cụ ML sẽ được tích hợp sau khi thống nhất dữ liệu đầu vào và
            API suy luận.
          </p>
        </div>
      </div>
      <div className="services-grid">
        {[
          {
            icon: Activity,
            title: "Nguy cơ đái tháo đường",
            text: "Dự kiến sử dụng model từ module ML của dự án.",
          },
          {
            icon: HeartPulse,
            title: "Nguy cơ tim mạch",
            text: "Dự kiến cung cấp kết quả và giới hạn của model theo dữ liệu đầu vào.",
          },
        ].map(({ icon: Icon, title, text }) => (
          <article className="panel service-card" key={title}>
            <span className="specialty-icon teal">
              <Icon size={30} aria-hidden="true" />
            </span>
            <h2>{title}</h2>
            <p>{text}</p>
            <span className="badge">Chưa kết nối API ML</span>
            <p className="small muted">
              Hiện chưa tính hoặc hiển thị điểm nguy cơ.
            </p>
          </article>
        ))}
      </div>
      <div className="panel inline-cta">
        <MessageCircle size={27} aria-hidden="true" />
        <div>
          <h3>Bạn đang có điều muốn trao đổi?</h3>
          <p>Có thể bắt đầu với trợ lý sức khỏe.</p>
        </div>
        <Link className="button button-primary" to="/tu-van">
          Mở tư vấn AI
          <ArrowUpRight size={17} aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}
