import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  Check,
  ChevronRight,
  FileHeart,
  HeartHandshake,
  HeartPulse,
  MessageCircle,
  ShieldCheck,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import { Link } from "react-router-dom";
import { SectionHeading } from "../../components/ui";
import { useClinicCatalog } from "./catalog";
import { ArticleCover, DoctorPortrait } from "./ClinicMedia";

export default function HomePage() {
  const { articles, doctors, bookableDoctors, specialties } =
    useClinicCatalog();
  return (
    <>
      <section className="hero">
        <div className="container hero-grid">
          <div className="hero-copy">
            <div className="hero-pill">
              <span className="status-dot" /> Một nơi để bắt đầu chăm sóc bản
              thân
            </div>
            <h1>
              Chăm sóc từ
              <br />
              sự thấu hiểu.
            </h1>
            <p>
              Sức khỏe của bạn xứng đáng được lắng nghe.
              <br className="desktop-break" /> Kết nối cùng bác sĩ và trợ lý AI
              để chủ động hơn
              <br className="desktop-break" /> trên hành trình chăm sóc sức
              khỏe.
            </p>
            <div className="hero-buttons">
              <Link className="button button-primary" to="/dat-lich">
                <CalendarDays size={18} aria-hidden="true" /> Đặt lịch khám{" "}
                <ArrowUpRight size={18} aria-hidden="true" />
              </Link>
              <Link className="button button-white" to="/tu-van">
                <MessageCircle size={18} aria-hidden="true" /> Tư vấn cùng AI
              </Link>
            </div>
            <div className="hero-reassurance">
              <ShieldCheck size={18} aria-hidden="true" />
              <span>Thông tin rõ ràng. Chăm sóc có sự đồng hành.</span>
            </div>
          </div>
          <div className="hero-visual">
            <div className="hero-image-wrap">
              <img
                src="/clinician-linh.jpg"
                alt=""
                width="600"
                height="680"
                fetchPriority="high"
              />
              <div className="image-caption">
                <span className="caption-icon">
                  <HeartHandshake size={23} aria-hidden="true" />
                </span>
                <div>
                  <strong>Lắng nghe để chăm sóc tốt hơn</strong>
                  <span>Từng câu chuyện sức khỏe đều quan trọng</span>
                </div>
              </div>
            </div>
            <div className="hero-floating">
              <div className="floating-icon">
                <HeartPulse size={23} aria-hidden="true" />
              </div>
              <div>
                <strong>Sức khỏe trong tầm tay</strong>
                <span>Kết nối AI và bác sĩ</span>
              </div>
              <span className="floating-check">
                <Check size={14} aria-hidden="true" />
              </span>
            </div>
            <span className="hero-cross cross-one" aria-hidden="true">
              +
            </span>
            <span className="hero-cross cross-two" aria-hidden="true">
              +
            </span>
          </div>
        </div>
      </section>
      <div className="container quick-actions">
        <Link to="/bac-si">
          <span className="quick-icon">
            <Stethoscope size={25} aria-hidden="true" />
          </span>
          <div>
            <strong>Tìm bác sĩ phù hợp</strong>
            <span>Theo chuyên khoa của bạn</span>
          </div>
          <ChevronRight size={19} aria-hidden="true" />
        </Link>
        <Link to="/tu-van">
          <span className="quick-icon blue">
            <MessageCircle size={25} aria-hidden="true" />
          </span>
          <div>
            <strong>Tư vấn sức khỏe AI</strong>
            <span>Chia sẻ điều bạn đang lo lắng</span>
          </div>
          <ChevronRight size={19} aria-hidden="true" />
        </Link>
        <Link to="/ho-so">
          <span className="quick-icon violet">
            <FileHeart size={25} aria-hidden="true" />
          </span>
          <div>
            <strong>Hồ sơ sức khỏe</strong>
            <span>Lưu giữ hành trình chăm sóc</span>
          </div>
          <ChevronRight size={19} aria-hidden="true" />
        </Link>
      </div>
      <section className="section container">
        <SectionHeading
          title="Bạn cần chăm sóc điều gì?"
          description="Khám và tư vấn theo từng nhu cầu sức khỏe."
          to="/chuyen-khoa"
          linkText="Tất cả chuyên khoa"
        />
        <div className="specialty-grid">
          {specialties.map(({ id, name, icon: Icon, color }) => (
            <Link to={`/chuyen-khoa/${id}`} className="specialty-tile" key={id}>
              <span className={`specialty-icon ${color}`}>
                <Icon size={29} strokeWidth={1.6} aria-hidden="true" />
              </span>
              <span>{name}</span>
              <ArrowUpRight
                size={16}
                className="tile-arrow"
                aria-hidden="true"
              />
            </Link>
          ))}
        </div>
      </section>
      <section className="container ai-section">
        <div className="ai-content">
          <span className="feature-label">
            <Sparkles size={16} aria-hidden="true" /> Trợ lý sức khỏe Medcare
          </span>
          <h2>
            Có điều muốn hỏi?
            <br />
            Bắt đầu bằng một cuộc trò chuyện.
          </h2>
          <p>
            Chia sẻ triệu chứng, hiểu thêm về sức khỏe và kết nối bác sĩ khi
            cần. Medcare giúp bạn chuẩn bị thông tin để buổi tư vấn hiệu quả
            hơn.
          </p>
          <ul className="check-list">
            <li>
              <Check size={16} aria-hidden="true" /> Khai thác thông tin theo
              từng vấn đề
            </li>
            <li>
              <Check size={16} aria-hidden="true" /> Tham khảo tài liệu y khoa
              có nguồn
            </li>
            <li>
              <Check size={16} aria-hidden="true" /> Bác sĩ tiếp nhận khi bạn
              cần hỗ trợ
            </li>
          </ul>
          <Link className="button button-primary" to="/tu-van">
            Bắt đầu trò chuyện
            <ArrowRight size={18} aria-hidden="true" />
          </Link>
          <small className="muted">
            AI hỗ trợ thông tin, không thay thế thăm khám trực tiếp.
          </small>
        </div>
        <div className="chat-preview">
          <div className="preview-header">
            <span className="ai-avatar">
              <Sparkles size={23} aria-hidden="true" />
            </span>
            <div>
              <strong>Medcare AI</strong>
              <span>Trợ lý sức khỏe của bạn</span>
            </div>
            <span className="preview-badge">AI</span>
          </div>
          <div className="preview-body">
            <div className="preview-message">
              Chào bạn! Hôm nay bạn muốn chia sẻ điều gì về sức khỏe?
            </div>
            <div className="preview-message preview-user">
              Tôi muốn chuẩn bị trước khi đi khám.
            </div>
            <div className="preview-message">
              Bạn có thể chia sẻ vấn đề đang gặp phải. Mình sẽ giúp ghi nhận các
              thông tin để bạn trao đổi với bác sĩ.
            </div>
            <Link className="preview-prompt" to="/tu-van">
              Chia sẻ câu chuyện của bạn{" "}
              <ArrowUpRight size={17} aria-hidden="true" />
            </Link>
          </div>
          <div className="preview-footer">
            <ShieldCheck size={14} aria-hidden="true" /> Minh họa cuộc hội thoại
          </div>
        </div>
      </section>
      {doctors.length > 0 && (
        <section className="section container">
          <SectionHeading
            title="Gặp người đồng hành của bạn"
            description="Lắng nghe tận tâm, chăm sóc theo nhu cầu của từng người."
            to="/bac-si"
            linkText="Xem đội ngũ bác sĩ"
          />
          <div className="doctor-grid">
            {doctors.slice(0, 3).map((doctor) => (
              <article className="doctor-card" key={doctor.id}>
                <Link to={`/bac-si/${doctor.id}`} className="doctor-image">
                  <DoctorPortrait doctor={doctor} />
                  <span className="doctor-specialty">
                    {doctor.title.replace("Bác sĩ ", "")}
                  </span>
                </Link>
                <div className="doctor-info">
                  {(doctor.is_sample || doctor.experience) && (
                    <span className="muted small">
                      {doctor.is_sample ? "Hồ sơ minh họa" : doctor.experience}
                    </span>
                  )}
                  <h3>
                    <Link to={`/bac-si/${doctor.id}`}>BS. {doctor.name}</Link>
                  </h3>
                  <div className="doctor-bottom">
                    <span>{doctor.title}</span>
                    <Link
                      className="round-link"
                      to={
                        bookableDoctors.includes(doctor)
                          ? `/dat-lich?doctor=${doctor.id}`
                          : `/bac-si/${doctor.id}`
                      }
                      aria-label={`Xem hồ sơ hoặc lịch khám của bác sĩ ${doctor.name}`}
                    >
                      <ArrowUpRight size={19} aria-hidden="true" />
                    </Link>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}
      <section className="care-band">
        <div className="container care-band-inner">
          <span className="care-band-icon">
            <HeartPulse size={39} strokeWidth={1.4} aria-hidden="true" />
          </span>
          <div>
            <h2>Hiểu sức khỏe, chủ động mỗi ngày.</h2>
            <p>
              Theo dõi hồ sơ và tìm hiểu các công cụ đánh giá nguy cơ của
              Medcare.
            </p>
          </div>
          <Link className="button button-white" to="/danh-gia">
            Khám phá công cụ
            <ArrowUpRight size={18} aria-hidden="true" />
          </Link>
        </div>
      </section>
      {articles.length > 0 && (
        <section className="section container">
          <SectionHeading
            title="Đọc thêm để chăm sóc tốt hơn"
            description="Những thông tin dễ hiểu cho hành trình sức khỏe của bạn."
            to="/cam-nang"
            linkText="Khám phá cẩm nang"
          />
          <div className="article-grid">
            {articles.slice(0, 3).map((article) => (
              <Link
                className="article-card"
                key={article.id}
                to={`/cam-nang/${article.id}`}
              >
                <ArticleCover article={article} />
                <div>
                  <span className="article-category">{article.category}</span>
                  <h3>{article.title}</h3>
                  <p>{article.excerpt}</p>
                  <span className="article-meta">
                    Đọc bài viết
                    <ArrowUpRight size={18} aria-hidden="true" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
