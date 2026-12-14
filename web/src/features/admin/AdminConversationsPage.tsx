import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  Link,
  useLocation,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { PageHeading } from "../../components/ui";
import { api, ApiError } from "../../lib/api-client";
import "./conversations.css";

const path = "/quan-tri/hoi-thoai";
const endpoint = "/admin/conversations";
const pageSize = 20;
const workflows: Record<string, string> = {
  COLLECTING: "Đang thu thập",
  WAITING_AGENT_2: "Chờ đánh giá AI",
  WAITING_DOCTOR: "Chờ bác sĩ",
  CONSULTING: "Bác sĩ tư vấn",
  COMPLETED: "Hoàn tất",
};
const reasons: Record<string, string> = {
  USER_REQUEST: "Người dùng yêu cầu",
  DANGER: "Dấu hiệu nguy hiểm",
  CLINICAL_REVIEW: "Cần bác sĩ đánh giá",
};
const notificationStatuses: Record<string, string> = {
  PENDING: "Chờ tiếp nhận",
  ACCEPTED: "Đã tiếp nhận",
  RESOLVED: "Đã xử lý",
};
const roles: Record<string, string> = {
  USER: "Người dùng",
  AI: "AI",
  DOCTOR: "Bác sĩ",
  SYSTEM: "Hệ thống",
};
const consultationStatuses: Record<string, string> = {
  NEED_MORE_INFO: "Cần bổ sung thông tin",
  READY_FOR_REVIEW: "Đã tổng hợp",
  HANDOFF_DOCTOR: "Cần bác sĩ đánh giá",
  FAILED: "Lỗi xử lý",
};
const riskLevels: Record<string, string> = {
  NOT_ASSESSED: "Chưa đánh giá",
  SAFE: "Chưa ghi nhận dấu hiệu nguy hiểm",
  DANGEROUS: "Có dấu hiệu nguy hiểm",
};

type Page<T> = { items: T[]; total: number };
type Row = {
  conversation_id: string;
  patient_id: string;
  message_count: number;
  updated_at: string | null;
  status: string | null;
  danger: boolean;
};
type ProcessingError = { stage: string; code: string; message: string };
type Message = {
  message_id: string;
  role: string;
  timestamp: string;
  content: string;
  doctor_id: string | null;
  case_ids: string[];
  processing_errors: ProcessingError[];
  retry_count: number;
};
type Notice = {
  message_id: string;
  case_id: string;
  reason: string;
  status: string;
  doctor_id: string | null;
  created_at: string;
  accepted_at: string | null;
  resolved_at: string | null;
};
type Fields = Record<string, unknown>;
type Detail = Pick<Row, "conversation_id" | "patient_id"> & {
  patient_info: Fields;
  medical_history: Fields;
  cases: {
    case_id: string;
    chief_complaint: string | null;
    current: boolean;
    status: string;
    active_doctor_id: string | null;
    workflow: { status: string };
    risk_assessment: { level: string; danger_signs: string[] };
    present_illness: Fields;
    clinical_data: Fields;
  }[];
  consultation: {
    status: string;
    summary: string | null;
    assessment: string | null;
    recommendations: string[];
    safety_decision: string | null;
    sources: {
      chunk_id: string;
      source: string;
      pages: number[];
      heading_path: string[];
    }[];
    error: ProcessingError | null;
  } | null;
};

const timestamp = new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "Asia/Ho_Chi_Minh",
});
const formatTime = (value: string | null) =>
  value ? timestamp.format(new Date(value)) : "—";

function Read<T>({
  url,
  children,
}: {
  url: string;
  children: (value: T) => ReactNode;
}) {
  const [result, setResult] = useState<T>();
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const request = new AbortController();
    api<T>(url, undefined, request.signal)
      .then((value) => {
        if (!request.signal.aborted) setResult(value);
      })
      .catch((cause) => {
        if (request.signal.aborted) return;
        setError(
          cause instanceof ApiError && cause.status === 404
            ? "Không tìm thấy hội thoại."
            : cause instanceof ApiError && [401, 403].includes(cause.status)
              ? "Phiên hiện tại không có quyền xem hội thoại. Vui lòng đăng nhập lại."
              : "Chưa tải được dữ liệu. Vui lòng thử lại.",
        );
      });
    return () => request.abort();
  }, [url, retry]);
  if (error)
    return (
      <div className="admin-read-state">
        <p role="alert">{error}</p>
        <button
          className="button button-outline"
          onClick={() => {
            setError("");
            setRetry((value) => value + 1);
          }}
        >
          Thử lại
        </button>
      </div>
    );
  return result ? (
    children(result)
  ) : (
    <p className="admin-read-state" role="status">
      Đang tải dữ liệu…
    </p>
  );
}

function readOffset(params: URLSearchParams) {
  const offset = Number(params.get("offset"));
  return Number.isSafeInteger(offset) && offset > 0 ? offset : 0;
}

function Pagination({
  offset,
  total,
  onChange,
}: {
  offset: number;
  total: number;
  onChange: (next: number) => void;
}) {
  if (!offset && total <= pageSize) return null;
  return (
    <nav className="admin-history-pagination" aria-label="Phân trang">
      <span>
        {offset < total
          ? offset +
            1 +
            "–" +
            Math.min(offset + pageSize, total) +
            " / " +
            total
          : total + " mục"}
      </span>
      <button
        className="button button-outline button-small"
        disabled={!offset}
        onClick={() => onChange(Math.max(0, offset - pageSize))}
      >
        Trang trước
      </button>
      <button
        className="button button-outline button-small"
        disabled={offset + pageSize >= total}
        onClick={() => onChange(offset + pageSize)}
      >
        Trang sau
      </button>
    </nav>
  );
}

function ConversationList() {
  const [params, setParams] = useSearchParams();
  const offset = readOffset(params);
  const query = new URLSearchParams({
    limit: String(pageSize),
    offset: String(offset),
  });
  for (const field of [
    "patient_id",
    "status",
    "date_from",
    "date_to",
    "danger",
  ]) {
    const value = params.get(field);
    if (value) query.set(field, value);
  }
  const url = endpoint + "?" + query;
  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const next = new URLSearchParams();
    for (const [key, value] of data) {
      const clean = String(value).trim();
      if (clean) next.set(key, clean);
    }
    setParams(next);
  }
  const filterKey = new URLSearchParams(query);
  filterKey.delete("offset");
  filterKey.delete("limit");
  return (
    <>
      <PageHeading
        title="Quản lý hội thoại"
        description="Tra cứu lịch sử tư vấn và theo dõi các yêu cầu chuyển bác sĩ."
      />
      <section className="admin-panel" aria-label="Danh sách hội thoại">
        <form
          className="admin-conversation-filters"
          key={String(filterKey)}
          onSubmit={filter}
        >
          <label>
            Mã người dùng
            <input
              name="patient_id"
              maxLength={200}
              defaultValue={query.get("patient_id") || ""}
              placeholder="Nhập mã người dùng…"
            />
          </label>
          <label>
            Trạng thái ca hiện tại
            <select name="status" defaultValue={query.get("status") || ""}>
              <option value="">Tất cả trạng thái</option>
              {Object.entries(workflows).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Từ ngày
            <input
              type="date"
              name="date_from"
              defaultValue={query.get("date_from") || ""}
            />
          </label>
          <label>
            Đến ngày
            <input
              type="date"
              name="date_to"
              defaultValue={query.get("date_to") || ""}
            />
          </label>
          <label className="admin-conversation-check">
            <input
              name="danger"
              type="checkbox"
              value="true"
              defaultChecked={query.get("danger") === "true"}
            />{" "}
            Có cảnh báo nguy hiểm
          </label>
          <div className="admin-filter-actions">
            <button className="button button-primary" type="submit">
              Lọc hội thoại
            </button>
            {filterKey.size > 0 && (
              <Link className="text-link" to={path}>
                Xóa bộ lọc
              </Link>
            )}
          </div>
        </form>
        <Read<Page<Row>> key={url} url={url}>
          {({ items, total }) => (
            <>
              <p className="admin-history-count">{total} hội thoại</p>
              {items.length ? (
                <div
                  className="admin-table-scroll"
                  tabIndex={0}
                  role="region"
                  aria-label="Bảng hội thoại"
                >
                  <table className="admin-table admin-conversations">
                    <thead>
                      <tr>
                        <th scope="col">Mã hội thoại</th>
                        <th scope="col">Mã người dùng</th>
                        <th scope="col">Trạng thái</th>
                        <th scope="col">Tin nhắn</th>
                        <th scope="col">Hoạt động gần nhất</th>
                      </tr>
                    </thead>
                    <tbody>
                      {items.map((item) => (
                        <tr key={item.conversation_id}>
                          <td>
                            <Link
                              className="text-link"
                              to={
                                path +
                                "/" +
                                encodeURIComponent(item.conversation_id)
                              }
                              state={{ filters: params.toString() }}
                            >
                              {item.conversation_id}
                            </Link>
                          </td>
                          <td>{item.patient_id}</td>
                          <td>
                            {item.status
                              ? workflows[item.status] || item.status
                              : "Chưa có ca"}
                            {item.danger && (
                              <small className="admin-danger-label">
                                Có cảnh báo nguy hiểm
                              </small>
                            )}
                          </td>
                          <td>{item.message_count}</td>
                          <td>{formatTime(item.updated_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="admin-read-state">
                  Không có hội thoại trên trang này.
                </p>
              )}
              <Pagination
                offset={offset}
                total={total}
                onChange={(value) => {
                  const next = new URLSearchParams(params);
                  next.set("offset", String(value));
                  setParams(next);
                }}
              />
            </>
          )}
        </Read>
      </section>
    </>
  );
}

const fieldLabels: Record<string, string> = {
  age: "Tuổi",
  sex: "Giới tính",
  pregnancy_status: "Tình trạng thai kỳ",
  conditions: "Bệnh nền",
  surgical_history: "Phẫu thuật",
  current_medications: "Thuốc đang dùng",
  allergies: "Dị ứng",
  family_history: "Tiền sử gia đình",
  onset: "Khởi phát",
  duration: "Thời gian kéo dài",
  episode_duration: "Thời lượng mỗi cơn",
  frequency: "Tần suất",
  course: "Diễn tiến",
  location: "Vị trí",
  character: "Tính chất",
  severity: "Mức độ",
  associated_symptoms: "Triệu chứng kèm theo",
  aggravating_factors: "Yếu tố làm nặng",
  relieving_factors: "Yếu tố làm giảm",
  vitals: "Sinh hiệu",
  lab_results: "Xét nghiệm",
  imaging: "Chẩn đoán hình ảnh",
  other: "Thông tin khác",
};
function fieldText(value: unknown): string {
  if (value == null) return "";
  if (Array.isArray(value))
    return value.map(fieldText).filter(Boolean).join(", ");
  if (typeof value === "object")
    return Object.entries(value)
      .map(([key, item]) => key + " · " + fieldText(item))
      .join(", ");
  return String(value);
}
function DataFields({ data }: { data: Fields }) {
  const entries = Object.entries(data)
    .map(([key, value]) => [key, fieldText(value)])
    .filter(([, value]) => value);
  return entries.length ? (
    <dl className="admin-history-fields">
      {entries.map(([key, value]) => (
        <div key={key}>
          <dt>{fieldLabels[key] || key}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  ) : (
    <p className="muted">Chưa có dữ liệu ghi nhận.</p>
  );
}

function Errors({ errors }: { errors: ProcessingError[] }) {
  return errors.map((error, index) => (
    <p className="admin-turn-error" key={index}>
      {error.stage} · {error.code} · {error.message}
    </p>
  ));
}

function History({
  base,
  offset,
  onOffset,
}: {
  base: string;
  offset: number;
  onOffset: (next: number) => void;
}) {
  const url = base + "/messages?limit=" + pageSize + "&offset=" + offset;
  return (
    <Read<Page<Message>> key={url} url={url}>
      {({ items, total }) => (
        <>
          {items.length ? (
            <ol className="admin-history-list">
              {items.map((message) => (
                <li key={message.message_id}>
                  <div className="admin-timeline-meta">
                    <strong>{roles[message.role] || message.role}</strong>
                    <time dateTime={message.timestamp}>
                      {formatTime(message.timestamp)}
                    </time>
                  </div>
                  {message.doctor_id && (
                    <small>Mã bác sĩ {message.doctor_id}</small>
                  )}
                  <p className="admin-message-content">{message.content}</p>
                  {message.retry_count > 0 && (
                    <small>Số lần thử lại: {message.retry_count}</small>
                  )}
                  <Errors errors={message.processing_errors} />
                </li>
              ))}
            </ol>
          ) : (
            <p className="admin-read-state">Chưa có tin nhắn trên trang này.</p>
          )}
          <Pagination offset={offset} total={total} onChange={onOffset} />
        </>
      )}
    </Read>
  );
}

function Handoffs({
  base,
  offset,
  onOffset,
}: {
  base: string;
  offset: number;
  onOffset: (next: number) => void;
}) {
  const url = base + "/handoffs?limit=" + pageSize + "&offset=" + offset;
  return (
    <Read<Page<Notice>> key={url} url={url}>
      {({ items, total }) => (
        <>
          {items.length ? (
            <ol className="admin-history-list">
              {items.map((item) => (
                <li key={item.case_id + ":" + item.message_id}>
                  <div className="admin-timeline-meta">
                    <strong>{reasons[item.reason] || item.reason}</strong>
                    <span className="admin-role">
                      {notificationStatuses[item.status] || item.status}
                    </span>
                  </div>
                  <dl className="admin-history-fields">
                    <div>
                      <dt>Mã ca</dt>
                      <dd>{item.case_id}</dd>
                    </div>
                    <div>
                      <dt>Bác sĩ tiếp nhận</dt>
                      <dd>{item.doctor_id || "Chưa tiếp nhận"}</dd>
                    </div>
                    <div>
                      <dt>Gửi yêu cầu</dt>
                      <dd>{formatTime(item.created_at)}</dd>
                    </div>
                    <div>
                      <dt>Tiếp nhận</dt>
                      <dd>{formatTime(item.accepted_at)}</dd>
                    </div>
                    <div>
                      <dt>Hoàn tất</dt>
                      <dd>{formatTime(item.resolved_at)}</dd>
                    </div>
                  </dl>
                </li>
              ))}
            </ol>
          ) : (
            <p className="admin-read-state">
              Chưa có yêu cầu chuyển bác sĩ trên trang này.
            </p>
          )}
          <Pagination offset={offset} total={total} onChange={onOffset} />
        </>
      )}
    </Read>
  );
}

function ClinicalOverview({ detail }: { detail: Detail }) {
  const result = detail.consultation;
  return (
    <div className="admin-clinical-overview">
      <section>
        <h2>Thông tin người bệnh</h2>
        <DataFields
          data={{ ...detail.patient_info, ...detail.medical_history }}
        />
      </section>
      <section>
        <h2>Các ca trong hội thoại</h2>
        {detail.cases.length ? (
          detail.cases.map((item) => (
            <details key={item.case_id} open={item.current}>
              <summary>
                {item.chief_complaint || "Ca chưa có triệu chứng chính"} ·{" "}
                {workflows[item.workflow.status] || item.workflow.status}
              </summary>
              <p
                className={
                  item.risk_assessment.level === "DANGEROUS"
                    ? "admin-danger-label"
                    : undefined
                }
              >
                {riskLevels[item.risk_assessment.level] ||
                  item.risk_assessment.level}
                {item.risk_assessment.danger_signs.length
                  ? " · " + item.risk_assessment.danger_signs.join(", ")
                  : ""}
              </p>
              <DataFields
                data={{ ...item.present_illness, ...item.clinical_data }}
              />
            </details>
          ))
        ) : (
          <p className="muted">Chưa ghi nhận ca nào.</p>
        )}
      </section>
      <section>
        <h2>Đánh giá gần nhất cho người dùng</h2>
        {result ? (
          <>
            <p>
              {consultationStatuses[result.status] || result.status}
              {result.safety_decision
                ? " · Kiểm tra Agent 3: " + result.safety_decision
                : ""}
            </p>
            {result.summary && <p>{result.summary}</p>}
            {result.assessment && result.assessment !== result.summary && (
              <p>{result.assessment}</p>
            )}
            {result.recommendations.length > 0 && (
              <ul className="admin-source-list">
                {result.recommendations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            )}
            {result.sources.length > 0 && (
              <>
                <h3>Nguồn tham khảo</h3>
                <ul className="admin-source-list">
                  {result.sources.map((item) => (
                    <li key={item.chunk_id}>
                      {/^(https?):\/\//i.test(item.source) ? (
                        <a
                          className="text-link"
                          href={item.source}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {item.source}
                        </a>
                      ) : (
                        item.source
                      )}
                      {item.pages.length > 0 && (
                        <small>Trang {item.pages.join(", ")}</small>
                      )}
                      {item.heading_path.length > 0 && (
                        <small>{item.heading_path.join(" / ")}</small>
                      )}
                    </li>
                  ))}
                </ul>
              </>
            )}
            {result.error && <Errors errors={[result.error]} />}
          </>
        ) : (
          <p className="muted">Chưa có đánh giá lưu cho người dùng.</p>
        )}
      </section>
    </div>
  );
}

const views = [
  ["messages", "Tin nhắn"],
  ["clinical", "Thông tin & đánh giá"],
  ["handoffs", "Chuyển bác sĩ"],
] as const;

function ConversationDetail({ id }: { id: string }) {
  const { state } = useLocation();
  const [params, setParams] = useSearchParams();
  const tab = params.get("view") || "messages";
  const view = views.some(([key]) => key === tab) ? tab : "messages";
  const offset = readOffset(params);
  const base = endpoint + "/" + encodeURIComponent(id);
  const back =
    typeof state?.filters === "string" ? path + "?" + state.filters : path;
  function onOffset(value: number) {
    setParams({ view, offset: String(value) }, { state });
  }
  return (
    <>
      <Link className="text-link admin-history-back" to={back}>
        Về danh sách hội thoại
      </Link>
      <Read<Detail> key={base} url={base}>
        {(detail) => (
          <>
            <PageHeading
              title="Chi tiết hội thoại"
              description={detail.conversation_id}
            />
            <p className="admin-history-owner">
              Mã người dùng <strong>{detail.patient_id}</strong>
            </p>
            <section className="admin-panel" aria-label="Chi tiết hội thoại">
              <nav
                className="admin-history-nav"
                aria-label="Nội dung hội thoại"
              >
                {views.map(([key, label]) => (
                  <Link
                    key={key}
                    to={"?view=" + key}
                    state={state}
                    aria-current={view === key ? "page" : undefined}
                  >
                    {label}
                  </Link>
                ))}
              </nav>
              {view === "messages" && (
                <History base={base} offset={offset} onOffset={onOffset} />
              )}
              {view === "clinical" && <ClinicalOverview detail={detail} />}
              {view === "handoffs" && (
                <Handoffs base={base} offset={offset} onOffset={onOffset} />
              )}
            </section>
          </>
        )}
      </Read>
    </>
  );
}

export default function AdminConversationsPage() {
  const { conversationId } = useParams();
  return conversationId ? (
    <ConversationDetail key={conversationId} id={conversationId} />
  ) : (
    <ConversationList />
  );
}
