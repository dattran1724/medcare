import { useState } from "react";
import { useSearchParams, useParams, Link } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  Check,
  Search,
} from "lucide-react";
import { money } from "../../lib/api-client";
import {
  useClinicCatalog,
  type Article,
  type ProfileMilestone,
  type SpecialtyTopic,
  type VisitPreparation,
} from "./catalog";
import { ArticleCover, DoctorPortrait } from "./ClinicMedia";
import "./clinic.css";

type Kind =
  "specialties" | "specialty" | "doctors" | "doctor" | "articles" | "article";

function normalize(value: string) {
  return value
    .toLocaleLowerCase("vi")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replace(/đ/g, "d")
    .trim();
}

function GuideLink({ article }: { article: Article }) {
  return (
    <Link className="clinic-guide-link" to={`/cam-nang/${article.id}`}>
      <div>
        <h3>{article.title}</h3>
        <p>{article.excerpt}</p>
      </div>
      <ArrowUpRight size={18} aria-hidden="true" />
    </Link>
  );
}

function VisitPlan({
  topic,
  preparation,
  hasGuide,
}: {
  topic?: SpecialtyTopic;
  preparation?: VisitPreparation | null;
  hasGuide: boolean;
}) {
  const [checked, setChecked] = useState<string[]>([]);
  const items = [...new Set(topic?.preparation ?? preparation?.items ?? [])];
  const assessment = topic?.assessment ?? [];
  const questions = topic?.questions ?? [];
  const source = topic?.source_url ?? preparation?.source_url;
  if (!topic && !items.length) return null;

  return (
    <section
      className="clinic-visit-checklist"
      id="visit-plan"
      aria-labelledby="visit-preparation"
    >
      <header className="clinic-visit-header">
        <h3 id="visit-preparation">
          {topic?.title || "Chuẩn bị trước buổi khám"}
        </h3>
        {topic && <p>{topic.summary}</p>}
      </header>
      {assessment.length > 0 && (
        <div className="clinic-visit-points">
          <h4>Bác sĩ thường đánh giá</h4>
          <ul>
            {assessment.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {questions.length > 0 && (
        <div className="clinic-visit-points">
          <h4>Có thể trao đổi với bác sĩ</h4>
          <ul>
            {questions.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {items.length > 0 && (
        <div className="clinic-visit-items">
          <h4>Thông tin cần chuẩn bị</h4>
          <ul>
            {items.map((item) => (
              <li key={item}>
                <label>
                  <input
                    type="checkbox"
                    checked={checked.includes(item)}
                    onChange={(event) => {
                      const selected = event.currentTarget.checked;
                      setChecked((current) =>
                        selected
                          ? [...current, item]
                          : current.filter((entry) => entry !== item),
                      );
                    }}
                  />
                  <span>{item}</span>
                </label>
              </li>
            ))}
          </ul>
          <p role="status">
            Đã chuẩn bị {checked.length}/{items.length} mục
          </p>
        </div>
      )}
      <div className="clinic-visit-links">
        {hasGuide && (
          <Link className="text-link" to="/cam-nang/chuan-bi-buoi-kham">
            Đọc cẩm nang đi khám <ArrowRight size={16} aria-hidden="true" />
          </Link>
        )}
        {source && (
          <a
            className="text-link"
            href={source}
            target="_blank"
            rel="noreferrer"
          >
            Tài liệu y khoa tham khảo{" "}
            <ArrowUpRight size={16} aria-hidden="true" />
          </a>
        )}
      </div>
    </section>
  );
}

function ProfileTimeline({
  title,
  entries,
  legacy,
}: {
  title: string;
  entries?: ProfileMilestone[];
  legacy?: string[];
}) {
  if (!entries?.length && !legacy?.length) return null;
  return (
    <section>
      <h2>{title}</h2>
      {entries?.length ? (
        <ol className="clinic-profile-timeline">
          {entries.map((entry, index) => (
            <li key={index}>
              <span className="clinic-profile-period">{entry.period}</span>
              <div>
                <h3>{entry.title}</h3>
                {entry.organization && (
                  <p>
                    <strong>{entry.organization}</strong>
                  </p>
                )}
                {entry.description && <p>{entry.description}</p>}
              </div>
            </li>
          ))}
        </ol>
      ) : null}
      {legacy?.length ? (
        <ul>
          {legacy.map((item, index) => (
            <li key={index}>{item}</li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

export default function ClinicPage({ kind }: { kind: Kind }) {
  const { articles, doctors, bookableDoctors, specialties, loading, error } =
    useClinicCatalog();
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const query = params.get("q") || "";
  const specialty = params.get("specialty") || "";
  const category = params.get("category") || "";
  const openOnly = params.get("booking") === "open";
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
  if (loading || error)
    return (
      <div className="container page">
        <p role={error ? "alert" : "status"}>
          {error || "Đang tải danh mục phòng khám…"}
        </p>
      </div>
    );
  if (kind === "specialty") {
    const entry = specialties.find((item) => item.id === id);
    if (!entry)
      return (
        <div className="container page">
          <h1>Không tìm thấy chuyên khoa</h1>
          <Link to="/chuyen-khoa">Xem danh sách chuyên khoa</Link>
        </div>
      );

    const { details, price, icon: Icon, color } = entry;
    const profiles = doctors.filter((doctor) => doctor.specialty === entry.id);
    const scheduled = bookableDoctors.find(
      (doctor) => doctor.specialty === entry.id,
    );
    const topics = details?.topics ?? [];
    const selectedTopic = topics.find(
      (item) => item.id === params.get("topic"),
    );
    const topic = selectedTopic ?? topics[0];
    const bookingQuery = new URLSearchParams({ specialty: entry.id });
    if (selectedTopic) bookingQuery.set("topic", selectedTopic.id);
    return (
      <div className="container page clinic-specialty-detail">
        <Link className="back-link" to="/chuyen-khoa">
          <ArrowLeft size={17} aria-hidden="true" /> Tất cả chuyên khoa
        </Link>
        <header className="clinic-specialty-hero">
          <span className={`specialty-icon ${color}`}>
            <Icon size={30} aria-hidden="true" />
          </span>
          <div>
            <h1>{entry.name}</h1>
            <p>{entry.description}</p>
            {details?.audience && (
              <p className="clinic-specialty-audience">{details.audience}</p>
            )}
          </div>
        </header>
        <div className="clinic-specialty-body">
          <aside className="clinic-specialty-booking panel">
            <h2>Lịch khám và bác sĩ</h2>
            {price !== null && !scheduled?.is_demo_booking && (
              <p className="clinic-specialty-price">
                <strong>{money(price)}</strong> / lượt khám
              </p>
            )}
            {scheduled ? (
              <>
                <Link
                  className="button button-primary"
                  to={`/dat-lich?${bookingQuery}`}
                >
                  <CalendarDays size={18} aria-hidden="true" />{" "}
                  {scheduled.is_demo_booking ? "Đặt lịch" : "Xem lịch khám"}
                </Link>
                {!scheduled.is_demo_booking && (
                  <p className="clinic-booking-hint">
                    Sau khi chọn ngày giờ và gửi yêu cầu, theo dõi xác nhận
                    trong Lịch hẹn của tôi.
                  </p>
                )}
              </>
            ) : (
              <p>Chuyên khoa chưa công bố lịch khám.</p>
            )}
            {profiles.length > 0 && (
              <Link className="text-link" to={`/bac-si?specialty=${entry.id}`}>
                {profiles.every((doctor) => doctor.is_sample)
                  ? "Xem hồ sơ bác sĩ"
                  : "Xem bác sĩ"}{" "}
                <ArrowUpRight size={16} aria-hidden="true" />
              </Link>
            )}
          </aside>
          {details && (
            <section
              className="clinic-specialty-content"
              aria-labelledby="specialty-scope"
            >
              <h2 id="specialty-scope">Phạm vi khám</h2>
              {topics.length > 0 ? (
                <div
                  className="clinic-specialty-topics"
                  role="group"
                  aria-label="Nhóm nội dung khám"
                >
                  {topics.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      aria-controls="visit-plan"
                      aria-pressed={topic?.id === item.id}
                      onClick={() => filter("topic", item.id)}
                    >
                      {item.title}
                    </button>
                  ))}
                </div>
              ) : (
                <ul>
                  {details.visit_topics.map((item, index) => (
                    <li key={index}>
                      <Check size={16} aria-hidden="true" /> {item}
                    </li>
                  ))}
                </ul>
              )}
              <VisitPlan
                key={`${entry.id}:${topic?.id ?? ""}`}
                topic={topic}
                preparation={details.preparation}
                hasGuide={articles.some(
                  (article) => article.id === "chuan-bi-buoi-kham",
                )}
              />
              {!topic &&
                details.source_url &&
                details.source_url !== details.preparation?.source_url && (
                  <a
                    className="text-link"
                    href={details.source_url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Nguồn tham khảo về chuyên khoa{" "}
                    <ArrowUpRight size={16} aria-hidden="true" />
                  </a>
                )}
            </section>
          )}
        </div>
      </div>
    );
  }
  if (kind === "doctor") {
    const doctor = doctors.find(
      (item) => item.id === id || item.sample_profile_id === id,
    );
    if (!doctor)
      return (
        <div className="container page">
          <h1>Không tìm thấy bác sĩ</h1>
          <Link to="/bac-si">Xem danh sách bác sĩ</Link>
        </div>
      );
    const service = specialties.find((item) => item.id === doctor.specialty);
    const profileSections = [
      { title: "Lĩnh vực khám", items: doctor.focus_areas },
      { title: "Đối tượng tiếp nhận", items: doctor.patient_groups },
      { title: "Nội dung buổi khám", items: doctor.visit_process },
      { title: "Chuẩn bị trước buổi khám", items: doctor.visit_preparation },
    ];
    return (
      <div className="container page clinic-doctor-profile">
        <Link className="back-link" to="/bac-si">
          <ArrowLeft size={17} aria-hidden="true" /> Đội ngũ bác sĩ
        </Link>
        <header className="clinic-doctor-heading">
          <DoctorPortrait doctor={doctor} />
          <div>
            <h1>BS. {doctor.name}</h1>
            <p>{doctor.position || doctor.title}</p>
            {doctor.department && <p>{doctor.department}</p>}
            {service && (
              <Link className="text-link" to={`/chuyen-khoa/${service.id}`}>
                {service.name} <ArrowUpRight size={16} aria-hidden="true" />
              </Link>
            )}
            {(doctor.is_sample || doctor.sample_profile_id) && (
              <p className="clinic-demo-profile">
                Hồ sơ minh họa. Chức danh và mốc nghề nghiệp là dữ liệu hư cấu.
              </p>
            )}
          </div>
        </header>
        <div className="clinic-doctor-profile-grid">
          <aside
            className="panel clinic-specialty-booking"
            aria-labelledby="doctor-booking-title"
          >
            <h2 id="doctor-booking-title">Lịch khám</h2>
            {bookableDoctors.includes(doctor) ? (
              <>
                {(doctor.is_demo_booking || doctor.sample_profile_id) && (
                  <p>Khung giờ dành cho đặt lịch thử nghiệm.</p>
                )}
                <Link
                  className="button button-primary"
                  to={`/dat-lich?doctor=${doctor.id}`}
                >
                  <CalendarDays size={18} aria-hidden="true" /> Đặt lịch khám
                </Link>
              </>
            ) : (
              <p>Bác sĩ chưa công bố lịch khám trực tuyến.</p>
            )}
          </aside>
          <div className="clinic-doctor-profile-body">
            {(doctor.description || doctor.experience) && (
              <section>
                <h2>Giới thiệu</h2>
                {doctor.description && <p>{doctor.description}</p>}
                {doctor.experience && <p>{doctor.experience}</p>}
              </section>
            )}
            {profileSections.map(({ title, items }) =>
              items?.length ? (
                <section key={title}>
                  <h2>{title}</h2>
                  <ul>
                    {items.map((item, index) => (
                      <li key={index}>{item}</li>
                    ))}
                  </ul>
                </section>
              ) : null,
            )}
            <ProfileTimeline
              title="Bằng cấp và đào tạo"
              entries={doctor.training_history}
              legacy={doctor.qualifications}
            />
            <ProfileTimeline
              title="Quá trình công tác"
              entries={doctor.career_history}
              legacy={doctor.work_history}
            />
            {doctor.profile_source_url && (
              <a
                className="text-link"
                href={doctor.profile_source_url}
                target="_blank"
                rel="noreferrer"
              >
                Nguồn thông tin hồ sơ{" "}
                <ArrowUpRight size={16} aria-hidden="true" />
              </a>
            )}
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
    const contents = article.paragraphs.flatMap((text, index) =>
      text.startsWith("## ") ? [{ index, title: text.slice(3) }] : [],
    );
    return (
      <article className="container page article-detail">
        <Link className="back-link" to="/cam-nang">
          <ArrowLeft size={17} aria-hidden="true" /> Cẩm nang sức khỏe
        </Link>
        <span className="article-category">{article.category}</span>
        <h1>{article.title}</h1>
        <p className="lead">{article.excerpt}</p>
        <ArticleCover article={article} />
        {contents.length > 0 && (
          <nav className="guide-contents" aria-label="Mục lục bài viết">
            <h2>Mục lục</h2>
            <ul>
              {contents.map(({ index, title }) => (
                <li key={index}>
                  <a href={`#phan-${index}`}>{title}</a>
                </li>
              ))}
            </ul>
          </nav>
        )}
        {article.paragraphs.map((text, index) =>
          text.startsWith("## ") ? (
            <h2
              className="guide-section-title"
              id={`phan-${index}`}
              key={index}
            >
              {text.slice(3)}
            </h2>
          ) : (
            <p key={index}>{text}</p>
          ),
        )}
        {article.source_url && (
          <a
            className="text-link guide-source"
            href={article.source_url}
            target="_blank"
            rel="noreferrer"
          >
            Đọc nguồn tham khảo <ArrowUpRight size={16} aria-hidden="true" />
          </a>
        )}
      </article>
    );
  }
  const searchTerm = normalize(query);
  const matches = (value: string) => {
    const normalized = normalize(value);
    return searchTerm.length > 0 && searchTerm.length <= 2
      ? normalized.split(/[^a-z0-9]+/).includes(searchTerm)
      : normalized.includes(searchTerm);
  };
  const matchingTopics = (topics: SpecialtyTopic[] = []) =>
    searchTerm
      ? topics.filter((topic) => matches(`${topic.title} ${topic.summary}`))
      : [];
  const openSpecialties = new Set(
    bookableDoctors.map((doctor) => doctor.specialty),
  );
  const filteredDoctors = doctors.filter(
    (item) =>
      matches([item.name, item.title, ...(item.focus_areas ?? [])].join(" ")) &&
      (!specialty || item.specialty === specialty) &&
      (!openOnly || (bookableDoctors.includes(item) && !item.is_demo_booking)),
  );
  const filteredSpecialties = specialties.filter(
    (item) =>
      (matches(
        `${item.name} ${item.description} ${item.details?.visit_topics.join(" ") ?? ""}`,
      ) ||
        matchingTopics(item.details?.topics).length > 0) &&
      (!specialty || item.id === specialty),
  );
  const filteredArticles = articles.filter(
    (item) =>
      matches(`${item.title} ${item.excerpt} ${item.category}`) &&
      (!category || item.category === category),
  );
  const emptyMessage = (
    <p className="empty-state" role="status">
      {query || specialty || category || openOnly
        ? "Chưa có kết quả phù hợp. Hãy thử đổi bộ lọc."
        : "Danh mục này chưa có nội dung công bố."}
    </p>
  );
  const search = (
    <label className="clinic-search">
      <Search size={18} aria-hidden="true" />
      <input
        type="search"
        aria-label="Tìm kiếm"
        placeholder={
          kind === "specialties"
            ? "Tìm chuyên khoa…"
            : kind === "doctors"
              ? "Tên bác sĩ hoặc lĩnh vực khám…"
              : "Tìm bài viết…"
        }
        value={query}
        onChange={(event) => filter("q", event.target.value)}
      />
    </label>
  );

  if (kind === "specialties") {
    return (
      <div className="container page clinic-specialties">
        <header className="clinic-specialties-intro">
          <h1>Chuyên khoa & dịch vụ</h1>
          <p>Tìm chuyên khoa theo nhu cầu thăm khám.</p>
          {search}
          {specialty && (
            <button
              className="clinic-reset"
              type="button"
              onClick={() => filter("specialty", "")}
            >
              Xem tất cả chuyên khoa <ArrowRight size={16} aria-hidden="true" />
            </button>
          )}
        </header>
        <section aria-label="Danh sách chuyên khoa">
          <p className="clinic-result-count">
            {filteredSpecialties.length} chuyên khoa
          </p>
          {filteredSpecialties.length === 0 && emptyMessage}
          <ul className="clinic-service-list">
            {filteredSpecialties.map(
              ({
                id: key,
                name,
                description,
                price,
                details,
                icon: Icon,
                color,
              }) => {
                const available = openSpecialties.has(key);
                const demo = bookableDoctors.some(
                  (doctor) =>
                    doctor.specialty === key && doctor.is_demo_booking,
                );
                const topic = matchingTopics(details?.topics)[0];
                return (
                  <li className="clinic-service" key={key}>
                    <span className={`specialty-icon ${color}`}>
                      <Icon size={26} aria-hidden="true" />
                    </span>
                    <div>
                      <h2>{name}</h2>
                      <p>{description}</p>
                      {topic && <small>Kết quả phù hợp: {topic.title}</small>}
                      {price !== null && !demo && (
                        <small>{money(price)} / lượt khám</small>
                      )}
                    </div>
                    <div className="clinic-service-action">
                      <span>
                        {demo
                          ? "Có lịch thử nghiệm"
                          : available
                            ? "Đã công bố lịch"
                            : "Chưa công bố lịch"}
                      </span>
                      <Link
                        className="text-link"
                        to={
                          topic
                            ? `/chuyen-khoa/${key}?topic=${topic.id}`
                            : `/chuyen-khoa/${key}`
                        }
                        aria-label={`Xem chuyên khoa ${name}`}
                      >
                        Xem chuyên khoa{" "}
                        <ArrowUpRight size={16} aria-hidden="true" />
                      </Link>
                    </div>
                  </li>
                );
              },
            )}
          </ul>
        </section>
      </div>
    );
  }

  if (kind === "doctors") {
    return (
      <div className="container page clinic-doctors">
        <header className="clinic-doctors-intro">
          <h1>Đội ngũ bác sĩ</h1>
          <p>Tìm bác sĩ theo tên, chuyên khoa hoặc lĩnh vực khám.</p>
          <div className="clinic-doctor-filters">
            {search}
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
          </div>
          <label className="clinic-doctor-open-filter">
            <input
              type="checkbox"
              checked={openOnly}
              onChange={(event) =>
                filter("booking", event.target.checked ? "open" : "")
              }
            />
            Chỉ hiện bác sĩ đã mở đặt lịch
          </label>
        </header>
        <p className="clinic-result-count">{filteredDoctors.length} hồ sơ</p>
        {filteredDoctors.length === 0 && emptyMessage}
        <div className="clinic-portrait-grid">
          {filteredDoctors.map((doctor) => (
            <article className="clinic-portrait-card" key={doctor.id}>
              <div className="clinic-portrait-media">
                <DoctorPortrait doctor={doctor} />
                {(doctor.is_sample || doctor.sample_profile_id) && (
                  <span>Hồ sơ minh họa</span>
                )}
              </div>
              <div className="clinic-portrait-info">
                <span className="clinic-kicker">{doctor.title}</span>
                <h2>BS. {doctor.name}</h2>
                <p>
                  {doctor.focus_areas?.slice(0, 2).join(" · ") ||
                    doctor.experience}
                </p>
                <p className="clinic-doctor-status">
                  {doctor.is_demo_booking
                    ? "Có lịch thử nghiệm"
                    : bookableDoctors.includes(doctor)
                      ? "Đã mở đặt lịch"
                      : "Chưa mở đặt lịch"}
                </p>
                <div className="clinic-portrait-actions">
                  <Link
                    className="text-link"
                    to={`/bac-si/${doctor.id}`}
                    aria-label={`Xem hồ sơ bác sĩ ${doctor.name}`}
                  >
                    Xem hồ sơ <ArrowUpRight size={17} aria-hidden="true" />
                  </Link>
                  {bookableDoctors.includes(doctor) && (
                    <Link
                      className="button button-primary button-small"
                      to={`/dat-lich?doctor=${doctor.id}`}
                    >
                      Đặt lịch khám
                    </Link>
                  )}
                </div>
              </div>
            </article>
          ))}
        </div>
      </div>
    );
  }

  const topics = [...new Set(articles.map((item) => item.category))];
  const groups = topics
    .map((topic) => ({
      topic,
      articles: filteredArticles.filter((item) => item.category === topic),
    }))
    .filter((group) => group.articles.length > 0);
  return (
    <div className="container page clinic-guides">
      <header className="clinic-guide-intro">
        <div className="clinic-guide-intro-copy">
          <h1>Cẩm nang sức khỏe</h1>
          <p>
            Hướng dẫn chăm sóc sức khỏe hằng ngày, có nguồn tham khảo để bạn đọc
            thêm.
          </p>
          {search}
        </div>
        <img
          className="clinic-guide-hero-image"
          src="/health-library-cover.webp"
          alt=""
          width={960}
          height={640}
        />
      </header>
      <div className="clinic-guide-topics" role="group" aria-label="Lọc chủ đề">
        {["", ...topics].map((topic) => (
          <button
            key={topic}
            type="button"
            aria-pressed={category === topic}
            onClick={() => filter("category", topic)}
          >
            {topic || "Tất cả chủ đề"}
          </button>
        ))}
      </div>
      {filteredArticles.length === 0 && emptyMessage}
      <div className="clinic-guide-directory">
        {groups.map(({ topic, articles: entries }, index) => (
          <section
            className="clinic-guide-category"
            key={topic}
            aria-labelledby={`guide-topic-${index}`}
          >
            <header className="clinic-guide-category-title">
              <h2 id={`guide-topic-${index}`}>{topic}</h2>
              <p>{entries.length} bài viết</p>
            </header>
            <ul>
              {entries.map((article) => (
                <li key={article.id}>
                  <GuideLink article={article} />
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
