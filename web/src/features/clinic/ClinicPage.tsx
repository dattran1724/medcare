import { useSearchParams, useParams, Link } from "react-router-dom";
import { ArrowLeft, ArrowUpRight, CalendarDays, Search } from "lucide-react";
import { DemoNote, PageHeading } from "../../components/ui";
import { money } from "../../lib/api-client";
import { articles, doctors, specialties } from "./data";

type Kind = "specialties" | "doctors" | "doctor" | "articles" | "article";
export default function ClinicPage({ kind }: { kind: Kind }) {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const query = params.get("q") || "";
  const specialty = params.get("specialty") || "";
  function filter(key: string, value: string) {
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        value ? next.set(key, value) : next.delete(key);
        return next;
      },
      { replace: true },
    );
  }
  if (kind === "doctor") {
    const doctor = doctors.find((item) => item.id === id);
    if (!doctor)
      return (
        <div className="container page">
          <h1>Không tìm thấy bác sĩ</h1>
          <Link to="/bac-si">Xem danh sách bác sĩ</Link>
        </div>
      );
    return (
      <div className="container page">
        <Link className="back-link" to="/bac-si">
          <ArrowLeft size={17} aria-hidden="true" /> Đội ngũ bác sĩ
        </Link>
        <div className="doctor-detail panel">
          <img
            src={doctor.image}
            alt={`Ảnh minh họa ${doctor.name}`}
            width="600"
            height="650"
          />
          <div>
            <span className="badge">{doctor.title}</span>
            <h1>BS. {doctor.name}</h1>
            <p>{doctor.experience}</p>
            <h2>Giới thiệu</h2>
            <p>{doctor.description}</p>
            <h2>Lịch tư vấn minh họa</h2>
            <p>Thứ 2 – Thứ 7 · 7:30 – 17:00</p>
            <Link
              className="button button-primary"
              to={`/dat-lich?doctor=${doctor.id}`}
            >
              <CalendarDays size={18} aria-hidden="true" /> Chọn lịch khám
            </Link>
            <DemoNote>
              Hồ sơ và ảnh bác sĩ dùng để minh họa giao diện đồ án.
            </DemoNote>
          </div>
        </div>
      </div>
    );
  }
  if (kind === "article") {
    const article = articles.find((item) => item.id === id);
    if (!article)
      return (
        <div className="container page">
          <h1>Bài viết không tồn tại</h1>
          <Link to="/cam-nang">Về cẩm nang</Link>
        </div>
      );
    return (
      <article className="container page article-detail">
        <Link className="back-link" to="/cam-nang">
          <ArrowLeft size={17} aria-hidden="true" /> Cẩm nang sức khỏe
        </Link>
        <span className="article-category">{article.category}</span>
        <h1>{article.title}</h1>
        <p className="lead">{article.excerpt}</p>
        <img
          src={article.image}
          alt="Minh họa nội dung bài viết"
          width="800"
          height="480"
        />
        {article.paragraphs.map((text) => (
          <p key={text}>{text}</p>
        ))}
        <DemoNote>
          Nội dung biên soạn minh họa cho đồ án. Chưa phải bài viết được bác sĩ
          duyệt.
        </DemoNote>
        <Link className="button button-primary" to="/tu-van">
          Trao đổi với trợ lý sức khỏe
        </Link>
      </article>
    );
  }
  const titles = {
    specialties: [
      "Chuyên khoa & dịch vụ",
      "Tìm điểm bắt đầu phù hợp với nhu cầu chăm sóc của bạn.",
    ],
    doctors: [
      "Đội ngũ bác sĩ",
      "Chọn chuyên khoa và tìm người đồng hành cùng sức khỏe của bạn.",
    ],
    articles: ["Cẩm nang sức khỏe", "Chuẩn bị tốt hơn, hiểu sức khỏe rõ hơn."],
  };
  const [title, description] = titles[kind];
  const matches = (name: string) =>
    name.toLocaleLowerCase("vi").includes(query.toLocaleLowerCase("vi"));
  const filteredDoctors = doctors.filter(
    (item) =>
      matches(item.name) && (!specialty || item.specialty === specialty),
  );
  const filteredSpecialties = specialties.filter(
    (item) => matches(item.name) && (!specialty || item.id === specialty),
  );
  const filteredArticles = articles.filter((item) => matches(item.title));
  return (
    <div className="container page">
      <PageHeading title={title} description={description} />
      <div className="filter-bar">
        <label className="search-field">
          <Search size={19} aria-hidden="true" />
          <input
            aria-label="Tìm kiếm"
            placeholder="Tìm theo tên…"
            value={query}
            onChange={(event) => filter("q", event.target.value)}
          />
        </label>
        {kind !== "articles" ? (
          <select
            aria-label="Lọc chuyên khoa"
            value={specialty}
            onChange={(event) => filter("specialty", event.target.value)}
          >
            <option value="">Tất cả chuyên khoa</option>
            {specialties.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        ) : null}
      </div>
      {kind === "specialties" ? (
        <div className="services-grid">
          {filteredSpecialties.map(
            ({
              id: key,
              name,
              description: text,
              price,
              icon: Icon,
              color,
            }) => (
              <article className="panel service-card" key={key}>
                <span className={`specialty-icon ${color}`}>
                  <Icon size={30} aria-hidden="true" />
                </span>
                <h2>{name}</h2>
                <p>{text}</p>
                <strong className="service-price">
                  {money(price)}
                  <small> / lượt khám demo</small>
                </strong>
                <Link
                  className="button button-outline"
                  to={`/dat-lich?specialty=${key}`}
                >
                  Chọn dịch vụ
                  <ArrowUpRight size={17} aria-hidden="true" />
                </Link>
              </article>
            ),
          )}
        </div>
      ) : kind === "doctors" ? (
        <div className="doctor-grid">
          {filteredDoctors.map((doctor) => (
            <article className="doctor-card" key={doctor.id}>
              <Link to={`/bac-si/${doctor.id}`} className="doctor-image">
                <img
                  src={doctor.image}
                  alt={`Ảnh minh họa bác sĩ ${doctor.name}`}
                  width="600"
                  height="500"
                  loading="lazy"
                />
              </Link>
              <div className="doctor-info">
                <span className="badge">{doctor.title}</span>
                <h2>
                  <Link to={`/bac-si/${doctor.id}`}>BS. {doctor.name}</Link>
                </h2>
                <p>{doctor.experience}</p>
                <Link
                  className="button button-primary"
                  to={`/dat-lich?doctor=${doctor.id}`}
                >
                  Đặt lịch khám
                </Link>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="article-grid">
          {filteredArticles.map((article) => (
            <Link
              className="article-card"
              key={article.id}
              to={`/cam-nang/${article.id}`}
            >
              <img
                src={article.image}
                alt=""
                width="800"
                height="480"
                loading="lazy"
              />
              <div>
                <span className="article-category">{article.category}</span>
                <h2>{article.title}</h2>
                <p>{article.excerpt}</p>
                <span className="article-meta">
                  {article.minutes} phút đọc
                  <ArrowUpRight size={18} aria-hidden="true" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
      {!(
        kind === "doctors"
          ? filteredDoctors
          : kind === "specialties"
            ? filteredSpecialties
            : filteredArticles
      ).length ? (
        <p className="empty-state" role="status">
          Chưa có kết quả. Hãy đổi từ khóa hoặc chuyên khoa.
        </p>
      ) : null}
      <DemoNote>
        {kind === "articles"
          ? "Bài viết minh họa, chưa được bác sĩ duyệt."
          : "Thông tin bác sĩ, dịch vụ và giá là dữ liệu minh họa của đồ án."}
      </DemoNote>
    </div>
  );
}
