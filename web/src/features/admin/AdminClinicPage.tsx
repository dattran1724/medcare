import { useEffect, useRef, useState, type FormEvent } from "react";
import { PageHeading } from "../../components/ui";
import { api } from "../../lib/api-client";
import type {
  ClinicEditor,
  ProfileMilestone,
  SpecialtyTopic,
} from "../clinic/catalog";

const sections = {
  specialties: "Chuyên khoa",
  doctors: "Hồ sơ bác sĩ",
  articles: "Cẩm nang",
};
type Section = keyof typeof sections;
const doctorFields = {
  focus_areas: "Lĩnh vực khám",
  patient_groups: "Đối tượng tiếp nhận",
  qualifications: "Bằng cấp và đào tạo",
  work_history: "Quá trình công tác bổ sung",
  visit_process: "Nội dung buổi khám",
  visit_preparation: "Chuẩn bị trước buổi khám",
} as const;
const doctorFieldKeys = Object.keys(
  doctorFields,
) as (keyof typeof doctorFields)[];
const days = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"];

const milestoneFields = {
  period: "Thời gian",
  title: "Bằng cấp hoặc vai trò",
  organization: "Đơn vị",
  description: "Nội dung",
} as const;
const milestoneKeys = Object.keys(
  milestoneFields,
) as (keyof typeof milestoneFields)[];

function MilestoneFields({
  name,
  title,
  entries = [],
}: {
  name: string;
  title: string;
  entries?: ProfileMilestone[];
}) {
  const [rows, setRows] = useState(entries.map((_, index) => index));
  const next = useRef(rows.length);
  return (
    <fieldset>
      <legend>{title}</legend>
      {rows.map((row, index) => (
        <fieldset key={row}>
          <legend>Mốc {index + 1}</legend>
          {milestoneKeys.map((key) => (
            <label key={key}>
              {milestoneFields[key]}
              <input
                name={`${name}_${key}`}
                defaultValue={entries[row]?.[key] ?? ""}
                maxLength={key === "period" ? 60 : 220}
                required={key === "period" || key === "title"}
              />
            </label>
          ))}
          <button
            type="button"
            className="button button-outline button-small"
            onClick={() =>
              setRows((previous) => previous.filter((id) => id !== row))
            }
          >
            Gỡ mốc
          </button>
        </fieldset>
      ))}
      {rows.length < 12 && (
        <button
          type="button"
          className="button button-outline button-small"
          onClick={() => {
            const row = next.current++;
            setRows((previous) => [...previous, row]);
          }}
        >
          Thêm mốc
        </button>
      )}
    </fieldset>
  );
}

function TopicFields({ topics = [] }: { topics?: SpecialtyTopic[] }) {
  const [rows, setRows] = useState(topics.map((_, index) => index));
  const nextRow = useRef(rows.length);
  return (
    <fieldset>
      <legend>Nhóm nội dung khám</legend>
      {rows.map((row, index) => {
        const topic = topics[row];
        return (
          <fieldset key={row} className="panel profile-form">
            <legend>Nhóm {index + 1}</legend>
            <label>
              Mã nhóm
              <input
                name="topic_id"
                defaultValue={topic?.id}
                pattern={"[a-z0-9][a-z0-9\\-]{0,63}"}
                required
              />
            </label>
            <label>
              Tên nhóm
              <input
                name="topic_title"
                defaultValue={topic?.title}
                maxLength={100}
                required
              />
            </label>
            <label>
              Mô tả phạm vi
              <textarea
                name="topic_summary"
                defaultValue={topic?.summary}
                maxLength={300}
                rows={2}
                required
              />
            </label>
            <label>
              Bác sĩ thường đánh giá (mỗi mục một dòng)
              <textarea
                name="topic_assessment"
                defaultValue={topic?.assessment?.join("\n")}
                rows={3}
              />
            </label>
            <label>
              Câu hỏi cho bác sĩ (mỗi mục một dòng)
              <textarea
                name="topic_questions"
                defaultValue={topic?.questions.join("\n")}
                rows={2}
                required
              />
            </label>
            <label>
              Chuẩn bị riêng (mỗi mục một dòng)
              <textarea
                name="topic_preparation"
                defaultValue={topic?.preparation.join("\n")}
                rows={2}
                required
              />
            </label>
            <label>
              Nguồn tiếng Việt
              <input
                name="topic_source"
                type="url"
                defaultValue={topic?.source_url}
                required
              />
            </label>
            <button
              className="button button-outline button-small"
              type="button"
              onClick={() =>
                setRows((current) => current.filter((entry) => entry !== row))
              }
            >
              Gỡ nhóm
            </button>
          </fieldset>
        );
      })}
      {rows.length < 12 && (
        <button
          type="button"
          className="button button-outline button-small"
          onClick={() => {
            const row = nextRow.current++;
            setRows((current) => [...current, row]);
          }}
        >
          Thêm nhóm nội dung
        </button>
      )}
    </fieldset>
  );
}

export default function AdminClinicPage() {
  const [catalog, setCatalog] = useState<ClinicEditor>();
  const [section, setSection] = useState<Section>("specialties");
  const [index, setIndex] = useState(-1);
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    api<ClinicEditor>("/admin/clinic", undefined, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setCatalog(value);
      })
      .catch((cause: Error) => {
        if (!controller.signal.aborted) setError(cause.message);
      });
    return () => controller.abort();
  }, [revision]);

  async function publish(next: ClinicEditor) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      setCatalog(
        await api<ClinicEditor>("/admin/clinic", next, undefined, "PUT"),
      );
      setIndex(-1);
      setNotice("Đã cập nhật nội dung công khai.");
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function edit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!catalog || busy) return;
    const values = new FormData(event.currentTarget);
    const field = (key: string) => String(values.get(key) || "").trim();
    const update = <T,>(items: T[], value: T) =>
      index < 0
        ? [...items, value]
        : items.map((item, position) => (position === index ? value : item));
    if (section === "specialties") {
      const audience = field("audience");
      const topics = field("visit_topics")
        .split("\n")
        .map((topic) => topic.trim())
        .filter(Boolean);
      const source = field("specialty_source_url");
      const prep = field("preparation_items")
        .split("\n")
        .map((item) => item.trim())
        .filter(Boolean);
      const prepSource = field("preparation_source_url");
      const fieldList = (name: string) =>
        values.getAll(name).map((value) => String(value).trim());
      const titles = fieldList("topic_title");
      const summaries = fieldList("topic_summary");
      const assessments = fieldList("topic_assessment");
      const questions = fieldList("topic_questions");
      const preparation = fieldList("topic_preparation");
      const sources = fieldList("topic_source");
      const lines = (value: string) =>
        value
          .split("\n")
          .map((item) => item.trim())
          .filter(Boolean);
      const groups = fieldList("topic_id").map((id, i) => ({
        id,
        title: titles[i],
        summary: summaries[i],
        assessment: lines(assessments[i]),
        questions: lines(questions[i]),
        preparation: lines(preparation[i]),
        source_url: sources[i],
      }));
      if (
        groups.some(
          ({ assessment }) =>
            assessment.length > 4 ||
            assessment.some((item) => item.length > 220),
        )
      ) {
        setError(
          "Nhập tối đa 4 nội dung đánh giá mỗi nhóm, mỗi nội dung tối đa 220 ký tự.",
        );
        return;
      }
      const hasDetails = Boolean(
        audience ||
        topics.length ||
        source ||
        prep.length ||
        prepSource ||
        groups.length,
      );
      if (hasDetails && (!audience || !topics.length)) {
        setError("Nhập đối tượng tiếp nhận và ít nhất một nội dung khám.");
        return;
      }
      if (topics.length > 10 || topics.some((topic) => topic.length > 160)) {
        setError(
          "Nhập tối đa 10 nội dung khám, mỗi nội dung tối đa 160 ký tự.",
        );
        return;
      }
      if (
        (prepSource && !prep.length) ||
        prep.length > 8 ||
        prep.some((item) => item.length > 220)
      ) {
        setError(
          "Khi có nguồn hướng dẫn, nhập ít nhất một mục chuẩn bị. Tối đa 8 mục, mỗi mục tối đa 220 ký tự.",
        );
        return;
      }
      const value = {
        id: field("id"),
        name: field("name"),
        description: field("description"),
        price: field("price") ? Number(field("price")) : null,
        location: field("location") || null,
        details: hasDetails
          ? {
              audience,
              visit_topics: topics,
              source_url: source || null,
              ...(groups.length || specialty?.details?.topics
                ? { topics: groups }
                : {}),
              preparation: prep.length
                ? { items: prep, source_url: prepSource || null }
                : null,
            }
          : null,
      };
      void publish({
        ...catalog,
        specialties: update(catalog.specialties, value),
      });
    } else if (section === "doctors") {
      const times = field("times")
        .split(/[\s,]+/)
        .filter(Boolean);
      if (
        times.some((time) => !/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(time))
      ) {
        setError("Dùng định dạng HH:MM cho khung giờ.");
        return;
      }
      const overrides = field("date_overrides")
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean);
      const dateOverrides: Record<string, string[]> = {};
      for (const line of overrides) {
        const match = /^(\d{4}-\d{2}-\d{2})\s*=\s*(.*)$/.exec(line);
        const slots = match?.[2].split(/[\s,]+/).filter(Boolean) ?? [];
        if (
          !match ||
          match[1] in dateOverrides ||
          slots.some((time) => !/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(time))
        ) {
          setError(
            "Mỗi ngày ngoại lệ chỉ nhập một lần, theo mẫu YYYY-MM-DD = HH:MM, HH:MM.",
          );
          return;
        }
        dateOverrides[match[1]] = slots;
      }
      const profile = Object.fromEntries(
        doctorFieldKeys.map((key) => [
          key,
          field(key)
            .split("\n")
            .map((line) => line.trim())
            .filter(Boolean),
        ]),
      );
      const readMilestones = (name: string) => {
        const fields = Object.fromEntries(
          milestoneKeys.map((key) => [
            key,
            values
              .getAll(`${name}_${key}`)
              .map((value) => String(value).trim()),
          ]),
        );
        return fields.period.map((period, index) => ({
          period,
          title: fields.title[index],
          organization: fields.organization[index] || null,
          description: fields.description[index] || null,
        }));
      };
      const value = {
        ...profile,
        sample_profile_id: doctor?.sample_profile_id,
        position: field("position") || null,
        department: field("department") || null,
        profile_source_url: field("profile_source_url") || null,
        training_history: readMilestones("training_history"),
        career_history: readMilestones("career_history"),
        portrait_url: field("portrait_url") || null,
        email: field("email"),
        specialty: field("specialty"),
        title: field("title"),
        experience: field("experience"),
        description: field("description"),
        times,
        date_overrides: dateOverrides,
        days: values.getAll("days").map(Number),
      };
      void publish({ ...catalog, doctors: update(catalog.doctors, value) });
    } else {
      const value = {
        id: field("id"),
        title: field("title"),
        category: field("category"),
        excerpt: field("excerpt"),
        source_url: field("source_url") || null,
        paragraphs: field("paragraphs")
          .split(/\n\s*\n/)
          .filter(Boolean),
      };
      void publish({ ...catalog, articles: update(catalog.articles, value) });
    }
  }

  function unpublish() {
    if (
      !catalog ||
      index < 0 ||
      !window.confirm("Gỡ mục này khỏi danh mục công khai?")
    )
      return;
    void publish({
      ...catalog,
      [section]: catalog[section].filter((_, position) => position !== index),
    });
  }

  const specialty =
    section === "specialties" ? catalog?.specialties[index] : undefined;
  const doctor = section === "doctors" ? catalog?.doctors[index] : undefined;
  const article = section === "articles" ? catalog?.articles[index] : undefined;
  return (
    <>
      <PageHeading
        title="Danh mục phòng khám"
        description="Cập nhật chuyên khoa, hồ sơ bác sĩ, khung giờ và bài viết hiển thị trên website."
      />
      {error && (
        <div className="error-note">
          <p role="alert">{error}</p>
          <button
            type="button"
            className="button button-outline"
            onClick={() => setRevision((value) => value + 1)}
          >
            Tải lại danh mục
          </button>
        </div>
      )}
      {notice && <p role="status">{notice}</p>}
      {catalog?.demo_schedule && (
        <section
          className="admin-panel profile-form"
          aria-label="Lịch thử nghiệm"
        >
          <p>
            Lịch thử nghiệm được dùng khi phòng khám chưa có lịch bác sĩ thực
            tế.
          </p>
          <button
            type="button"
            className="button button-outline button-small"
            disabled={busy}
            onClick={() => void publish({ ...catalog, demo_schedule: null })}
          >
            Tắt lịch thử nghiệm
          </button>
        </section>
      )}
      {!catalog && !error && <p role="status">Đang tải danh mục…</p>}
      {catalog && (
        <section className="admin-panel profile-form">
          <div className="form-grid">
            <label>
              Mục nội dung
              <select
                value={section}
                disabled={busy}
                onChange={(event) => {
                  setSection(event.target.value as Section);
                  setIndex(-1);
                  setNotice("");
                }}
              >
                {Object.entries(sections).map(([key, label]) => (
                  <option value={key} key={key}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Bản ghi
              <select
                value={index}
                disabled={busy}
                onChange={(event) => setIndex(Number(event.target.value))}
              >
                <option value={-1}>Thêm mới</option>
                {catalog[section].map((item, position) => (
                  <option value={position} key={position}>
                    {"email" in item
                      ? item.email
                      : "name" in item
                        ? item.name
                        : item.title}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <form key={`${section}:${index}:${catalog.revision}`} onSubmit={edit}>
            <fieldset disabled={busy}>
              {section !== "doctors" && (
                <label>
                  Mã URL{" "}
                  <input
                    name="id"
                    defaultValue={specialty?.id || article?.id}
                    pattern={"[a-z0-9][a-z0-9\\-]{0,63}"}
                    required
                  />
                </label>
              )}
              {section === "specialties" && (
                <>
                  <label>
                    Tên chuyên khoa
                    <input
                      name="name"
                      defaultValue={specialty?.name}
                      maxLength={100}
                      required
                    />
                  </label>
                  <label>
                    Mô tả
                    <textarea
                      name="description"
                      defaultValue={specialty?.description}
                      maxLength={600}
                      required
                    />
                  </label>
                  <label>
                    Giá công bố (VNĐ)
                    <input
                      type="number"
                      name="price"
                      min={0}
                      max={100000000}
                      defaultValue={specialty?.price ?? ""}
                    />
                  </label>
                  <label>
                    Địa điểm khám
                    <input
                      name="location"
                      defaultValue={specialty?.location ?? ""}
                      maxLength={250}
                    />
                  </label>

                  <label>
                    Đối tượng tiếp nhận
                    <textarea
                      name="audience"
                      defaultValue={specialty?.details?.audience}
                      maxLength={350}
                      rows={2}
                    />
                  </label>
                  <label>
                    Nội dung khám (mỗi mục một dòng)
                    <textarea
                      name="visit_topics"
                      defaultValue={specialty?.details?.visit_topics.join("\n")}
                      rows={4}
                    />
                  </label>
                  <label>
                    Nguồn tham khảo chuyên khoa
                    <input
                      name="specialty_source_url"
                      type="url"
                      defaultValue={specialty?.details?.source_url || ""}
                    />
                  </label>
                  <label>
                    Chuẩn bị trước buổi khám (mỗi mục một dòng)
                    <textarea
                      name="preparation_items"
                      defaultValue={specialty?.details?.preparation?.items.join(
                        "\n",
                      )}
                      rows={4}
                    />
                  </label>
                  <label>
                    Nguồn hướng dẫn chuẩn bị
                    <input
                      name="preparation_source_url"
                      type="url"
                      defaultValue={
                        specialty?.details?.preparation?.source_url || ""
                      }
                    />
                  </label>
                  <TopicFields topics={specialty?.details?.topics} />
                </>
              )}
              {section === "doctors" && (
                <>
                  <label>
                    Email tài khoản bác sĩ
                    <input
                      type="email"
                      name="email"
                      defaultValue={doctor?.email}
                      required
                    />
                  </label>
                  <label>
                    Chuyên khoa
                    <select
                      name="specialty"
                      defaultValue={doctor?.specialty || ""}
                      required
                    >
                      <option value="">Chọn chuyên khoa</option>
                      {catalog.specialties.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Chức danh
                    <input
                      name="title"
                      defaultValue={doctor?.title}
                      maxLength={120}
                      required
                    />
                  </label>
                  <label>
                    Thông tin kinh nghiệm
                    <input
                      name="experience"
                      defaultValue={doctor?.experience}
                      maxLength={120}
                    />
                  </label>
                  <label>
                    Giới thiệu
                    <textarea
                      name="description"
                      defaultValue={doctor?.description}
                      maxLength={1600}
                    />
                  </label>
                  <label>
                    Đường dẫn ảnh bác sĩ
                    <input
                      name="portrait_url"
                      type="url"
                      defaultValue={doctor?.portrait_url || ""}
                    />
                  </label>
                  <label>
                    Vai trò hiện tại
                    <input
                      name="position"
                      defaultValue={doctor?.position ?? ""}
                      maxLength={220}
                    />
                  </label>
                  <label>
                    Đơn vị công tác
                    <input
                      name="department"
                      defaultValue={doctor?.department ?? ""}
                      maxLength={220}
                    />
                  </label>
                  <label>
                    Đường dẫn nguồn thông tin hồ sơ
                    <input
                      name="profile_source_url"
                      type="url"
                      defaultValue={doctor?.profile_source_url ?? ""}
                    />
                  </label>
                  {doctorFieldKeys.map((key) => (
                    <label key={key}>
                      {doctorFields[key]} (mỗi mục một dòng)
                      <textarea
                        name={key}
                        rows={3}
                        defaultValue={doctor?.[key]?.join("\n")}
                      />
                    </label>
                  ))}
                  <MilestoneFields
                    name="training_history"
                    title="Các mốc đào tạo"
                    entries={doctor?.training_history}
                  />
                  <MilestoneFields
                    name="career_history"
                    title="Các mốc công tác"
                    entries={doctor?.career_history}
                  />
                  <fieldset>
                    <legend>Ngày làm việc hằng tuần</legend>
                    <div className="button-row">
                      {days.map((day, i) => (
                        <label key={day}>
                          <input
                            type="checkbox"
                            name="days"
                            value={i}
                            defaultChecked={doctor?.days.includes(i)}
                          />
                          {day}
                        </label>
                      ))}
                    </div>
                  </fieldset>
                  <label>
                    Khung giờ (HH:MM, phân cách bằng dấu phẩy)
                    <input
                      name="times"
                      defaultValue={doctor?.times.join(", ")}
                    />
                  </label>
                  <label>
                    Lịch riêng theo ngày
                    <textarea
                      name="date_overrides"
                      rows={4}
                      defaultValue={Object.entries(doctor?.date_overrides ?? {})
                        .map(([date, slots]) => date + " = " + slots.join(", "))
                        .join("\n")}
                    />
                    <small>
                      Mỗi dòng theo mẫu YYYY-MM-DD = 08:00, 09:30. Để trống phần
                      giờ sau dấu = nếu bác sĩ nghỉ cả ngày.
                    </small>
                  </label>
                </>
              )}
              {section === "articles" && (
                <>
                  <label>
                    Tiêu đề
                    <input
                      name="title"
                      defaultValue={article?.title}
                      maxLength={160}
                      required
                    />
                  </label>
                  <label>
                    Chủ đề
                    <input
                      name="category"
                      defaultValue={article?.category}
                      maxLength={80}
                      required
                    />
                  </label>
                  <label>
                    Tóm tắt
                    <textarea
                      name="excerpt"
                      defaultValue={article?.excerpt}
                      maxLength={350}
                      required
                    />
                  </label>
                  <label>
                    Đường dẫn nguồn tham khảo
                    <input
                      name="source_url"
                      type="url"
                      defaultValue={article?.source_url || ""}
                    />
                  </label>
                  <label>
                    Nội dung (cách đoạn bằng một dòng trống)
                    <textarea
                      name="paragraphs"
                      defaultValue={article?.paragraphs.join("\n\n")}
                      rows={9}
                      required
                    />
                    <small>
                      Ngăn các đoạn bằng một dòng trống. Thêm ## trước tiêu đề
                      mục để tạo mục lục.
                    </small>
                  </label>
                </>
              )}
              <div className="button-row">
                <button className="button button-primary" type="submit">
                  Lưu và công bố
                </button>
                {index >= 0 && (
                  <button
                    className="button button-outline"
                    type="button"
                    onClick={unpublish}
                  >
                    Gỡ công bố
                  </button>
                )}
              </div>
            </fieldset>
          </form>
        </section>
      )}
    </>
  );
}
