import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  ArrowDown,
  ArrowLeft,
  ClipboardCheck,
  Files,
  MessageCircle,
  MoreHorizontal,
  RefreshCw,
  Send,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ApiError, dateLabel } from "../../lib/api-client";
import HealthHistory from "../profile/HealthHistory";
import type { Message } from "../chatbot/api";
import {
  doctorApi,
  doctorHome,
  doctorTime,
  patientLabel,
  type DoctorHealthProfile,
  type DoctorSession,
  type DoctorSummary,
  type HandoffAction,
  type HandoffContent,
} from "./api";

const roles = {
  USER: "Người bệnh",
  DOCTOR: "Bác sĩ",
  AI: "AI",
  SYSTEM: "Hệ thống",
};
const actions = {
  RETURN_TO_AI: {
    label: "Trả về AI",
    confirm: "Xác nhận trả về AI",
    completed: "Bác sĩ đã trả hội thoại về AI.",
  },
  CLOSE_CASE: {
    label: "Kết thúc ca",
    confirm: "Xác nhận kết thúc ca",
    completed: "Bác sĩ đã kết thúc ca.",
  },
  CLEAR_DANGER: {
    label: "Gỡ cảnh báo và trả về AI",
    confirm: "Xác nhận gỡ cảnh báo và trả về AI",
    completed: "Bác sĩ đã tắt cảnh báo và trả hội thoại về AI.",
  },
};
type Draft = { draft_id: string; content: HandoffContent };
const caseTabs = [
  { key: "chat", label: "Trao đổi", icon: MessageCircle },
  { key: "profile", label: "Hồ sơ", icon: Files },
  { key: "conclusion", label: "Kết luận", icon: ClipboardCheck },
] as const;
type CaseTab = (typeof caseTabs)[number]["key"];

function conflicted(error: unknown) {
  return error instanceof ApiError && error.status === 409;
}

function transcriptText(message: Message) {
  if (message.role !== "SYSTEM" || !message.message_id.startsWith("handoff_"))
    return message.content;
  return message.content.replace(
    /^Doctor \S+ confirmed (RETURN_TO_AI|CLOSE_CASE|CLEAR_DANGER) for \S+\.$/,
    (_, action: HandoffAction) => actions[action].completed,
  );
}

export default function DoctorCase() {
  const { conversationId, caseId } = useParams();
  if (!conversationId || !caseId) return null;
  return (
    <CaseView
      key={conversationId + "/" + caseId}
      id={conversationId}
      caseId={caseId}
    />
  );
}

function CaseView({ id, caseId }: { id: string; caseId: string }) {
  const [tab, setTab] = useState<CaseTab>();
  const [session, setSession] = useState<DoctorSession | null>();
  const [summary, setSummary] = useState<DoctorSummary>();
  const [readError, setReadError] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const [text, setText] = useState("");
  const [canJumpToLatest, setCanJumpToLatest] = useState(false);
  const [draft, setDraft] = useState<Draft>();
  const [action, setAction] = useState<HandoffAction>("RETURN_TO_AI");
  const [stale, setStale] = useState(false);
  const operation = useRef(false);
  const messageRequest = useRef<{ message_id: string; content: string } | null>(
    null,
  );
  const item = session?.conversation.clinical_state.cases.find(
    (entry) => entry.case_id === caseId,
  );
  const active = item?.response_mode === "DOCTOR_ACTIVE";
  const danger = item
    ? item.risk_assessment.level === "DANGEROUS"
    : summary?.risk_level === "DANGEROUS";
  const messages = session?.conversation.messages ?? [];
  const latestMessageId = messages.at(-1)?.message_id;
  const canDraft = messages.some((message) => message.role === "DOCTOR");
  const currentTab = session
    ? (tab ??
      (active ? "chat" : item?.doctor_handoff ? "conclusion" : "profile"))
    : "profile";
  const transcript = useRef<HTMLOListElement>(null);
  const nearLatest = useRef(true);

  useEffect(() => {
    if (currentTab === "chat" && transcript.current && nearLatest.current) {
      transcript.current.scrollTop = transcript.current.scrollHeight;
    }
  }, [currentTab, latestMessageId]);

  useEffect(() => {
    const list = transcript.current;
    if (currentTab !== "chat" || !list) return;
    const observer = new ResizeObserver(() => {
      if (nearLatest.current) list.scrollTop = list.scrollHeight;
    });
    observer.observe(list);
    return () => observer.disconnect();
  }, [currentTab]);

  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    setReadError("");
    void Promise.all([
      doctorApi.load(id, caseId, signal).catch((cause) => {
        // A queued case exposes only its summary until a doctor takes it.
        if (cause instanceof ApiError && cause.status === 404) return null;
        throw cause;
      }),
      doctorApi.summary(id, caseId, signal),
    ])
      .then(([value, overview]) => {
        if (signal.aborted) return;
        setSession(value);
        setSummary(overview);
      })
      .catch((cause) => {
        if (signal.aborted) return;
        setSession(undefined);
        setSummary(undefined);
        setReadError(
          cause instanceof ApiError && [403, 404, 409].includes(cause.status)
            ? "Ca này không còn trong phạm vi truy cập của bạn."
            : "Chưa tải được ca. Hãy thử lại.",
        );
      });
    return () => controller.abort();
  }, [id, caseId, revision]);

  useEffect(() => {
    if (!active || !latestMessageId) return;
    const controller = new AbortController();
    doctorApi
      .summary(id, caseId, controller.signal)
      .then((overview) => {
        if (!controller.signal.aborted) setSummary(overview);
      })
      .catch(() => {}); // Keep the last confirmed summary if a refresh fails.
    return () => controller.abort();
  }, [id, caseId, active, latestMessageId]);

  useEffect(() => {
    if (!active || busy) return;
    const controller = new AbortController();
    const signal = controller.signal;
    let running = false;
    async function refresh() {
      if (running || operation.current || document.hidden) return;
      running = true;
      try {
        const current = await doctorApi.load(id, caseId, signal);
        if (!signal.aborted && !operation.current) setSession(current);
      } catch (cause) {
        if (
          !signal.aborted &&
          !operation.current &&
          cause instanceof ApiError &&
          [401, 403, 404].includes(cause.status)
        ) {
          setSummary(undefined);
          setSession(undefined);
          setDraft(undefined);
          setReadError(
            "Phiên hoặc quyền truy cập ca đã thay đổi. Hãy tải lại.",
          );
        }
      } finally {
        running = false;
      }
    }
    const timer = window.setInterval(refresh, 3000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [id, caseId, active, busy]);

  async function run(
    task: () => Promise<void>,
    onError: (error: unknown) => void,
  ) {
    if (operation.current) return;
    operation.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await task();
    } catch (cause) {
      onError(cause);
    } finally {
      operation.current = false;
      setBusy(false);
    }
  }
  function accept() {
    void run(
      async () => {
        setSession(await doctorApi.accept(id, caseId));
        setNotice("Đã tiếp nhận ca.");
      },
      (cause) =>
        setError(
          conflicted(cause)
            ? "Ca đã thay đổi hoặc có bác sĩ khác tiếp nhận. Hãy làm mới để kiểm tra."
            : "Chưa tiếp nhận được ca. Hãy làm mới để kiểm tra.",
        ),
    );
  }
  function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = text.trim();
    if (!active || !content) return;
    void run(
      async () => {
        const previous = messageRequest.current;
        const request =
          previous?.content === content
            ? previous
            : { message_id: "doctor_" + crypto.randomUUID(), content };
        messageRequest.current = request;
        const message = await doctorApi.send(id, caseId, request);
        setSession(
          (current) =>
            current && {
              ...current,
              conversation: {
                ...current.conversation,
                messages: current.conversation.messages.some(
                  (entry) => entry.message_id === message.message_id,
                )
                  ? current.conversation.messages
                  : [...current.conversation.messages, message],
              },
            },
        );
        messageRequest.current = null;
        setText("");
      },
      () => setError("Chưa gửi được tin nhắn. Hãy thử lại."),
    );
  }
  function prepare() {
    void run(
      async () => {
        setDraft(await doctorApi.draft(id, caseId));
        setAction("RETURN_TO_AI");
        setStale(false);
      },
      () =>
        setError(
          "Chưa tạo được bản bàn giao. Hãy kiểm tra lại tin nhắn của ca.",
        ),
    );
  }
  function clearDanger() {
    if (!session || !window.confirm("Tắt cảnh báo nguy hiểm của ca này?"))
      return;
    void run(
      async () => {
        setSession(
          await doctorApi.clearDanger(
            id,
            caseId,
            messages.at(-1)?.message_id ?? null,
          ),
        );
        if (draft) setStale(true);
        setNotice("Đã tắt cảnh báo. Bạn vẫn đang phụ trách ca này.");
        setRevision((value) => value + 1);
      },
      (cause) => {
        if (conflicted(cause)) setRevision((value) => value + 1);
        setError(
          conflicted(cause)
            ? "Ca đã thay đổi. Xem lại các tin nhắn mới trước khi tắt cảnh báo."
            : "Chưa tắt được cảnh báo. Hãy thử lại.",
        );
      },
    );
  }
  function handoff(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft || stale || !active) return;
    const values = new FormData(event.currentTarget);
    const read = (key: string) => String(values.get(key) || "").trim();
    const text = read("summary");
    if (!text) {
      setError("Nhập tóm tắt trước khi xác nhận.");
      return;
    }
    void run(
      async () => {
        const result = await doctorApi.handoff(
          id,
          caseId,
          draft.draft_id,
          action,
          {
            summary: text,
            conclusion: read("conclusion") || null,
            instructions: read("instructions") || null,
            follow_up: read("follow_up") || null,
          },
        );
        setSession(result);
        setDraft(undefined);
        setTab("conclusion");
        setNotice("Đã lưu nội dung bàn giao.");
        setRevision((value) => value + 1);
      },
      (cause) => {
        if (conflicted(cause)) {
          setStale(true);
          setRevision((value) => value + 1);
          setError(
            "Ca đã có thay đổi. Hãy tạo bản nháp mới và kiểm tra lại trước khi xác nhận.",
          );
        } else setError("Chưa xác nhận được bàn giao. Hãy thử lại.");
      },
    );
  }
  return (
    <div className="doctor-case" data-view={currentTab}>
      <header className="doctor-case-heading">
        <Link
          className="button button-outline doctor-back"
          to={doctorHome}
          aria-label="Về hàng đợi"
          title="Về hàng đợi"
        >
          <ArrowLeft size={18} aria-hidden="true" />
        </Link>
        <div className="doctor-case-patient">
          <h1>
            {patientLabel(
              summary?.patient,
              session?.conversation.clinical_state.patient_info?.age ??
                summary?.patient?.age,
            )}
          </h1>
          <p className="muted">
            {item?.chief_complaint || "Chi tiết ca tư vấn"}
          </p>
        </div>
        <div className="doctor-case-toolbar">
          <span className="doctor-case-status" data-active={active}>
            {active
              ? "Đang phụ trách"
              : item?.doctor_handoff
                ? "Đã bàn giao"
                : "Chờ tiếp nhận"}
          </span>
          <details
            className="doctor-case-menu"
            onBlur={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget)) {
                event.currentTarget.open = false;
              }
            }}
            onKeyDown={(event) => {
              if (event.key !== "Escape" || !event.currentTarget.open) return;
              event.currentTarget.open = false;
              event.currentTarget.querySelector("summary")?.focus();
            }}
          >
            <summary
              className="button button-outline"
              aria-label="Thao tác với ca"
              title="Thao tác với ca"
            >
              <MoreHorizontal size={18} aria-hidden="true" />
            </summary>
            <button
              type="button"
              className="button button-outline doctor-case-refresh"
              disabled={busy}
              onClick={(event) => {
                const menu = event.currentTarget.closest("details");
                menu?.querySelector("summary")?.focus();
                if (menu) menu.open = false;
                setRevision((value) => value + 1);
              }}
            >
              <RefreshCw size={15} aria-hidden="true" /> Làm mới ca
            </button>
          </details>
        </div>
      </header>
      {readError ? (
        <p className="error-note" role="alert">
          {readError}
        </p>
      ) : !summary ? (
        <p role="status">Đang tải ca…</p>
      ) : (
        <>
          {danger && (
            <div className="doctor-warning">
              <AlertTriangle size={20} aria-hidden="true" />
              <div className="doctor-warning-content">
                <strong>Ca có cảnh báo nguy hiểm</strong>
                {item?.risk_assessment.danger_signs.length ? (
                  <details>
                    <summary>Xem chi tiết sàng lọc</summary>
                    <ul>
                      {item.risk_assessment.danger_signs.map((sign, index) => (
                        <li key={index}>{sign}</li>
                      ))}
                    </ul>
                  </details>
                ) : null}
              </div>
              {active && (
                <button
                  className="button button-outline button-small"
                  type="button"
                  disabled={busy}
                  onClick={clearDanger}
                >
                  Tắt cảnh báo
                </button>
              )}
            </div>
          )}
          {error && (
            <p className="error-note" role="alert">
              {error}
            </p>
          )}
          {notice && (
            <p className="doctor-notice" role="status">
              {notice}
            </p>
          )}
          {session && (
            <div
              className="doctor-case-tabs"
              role="tablist"
              aria-label="Nội dung ca tư vấn"
            >
              {caseTabs.map(({ key, label, icon: Icon }, index) => (
                <button
                  key={key}
                  type="button"
                  role="tab"
                  id={`case-tab-${key}`}
                  aria-selected={currentTab === key}
                  aria-controls={`case-panel-${key}`}
                  tabIndex={currentTab === key ? 0 : -1}
                  onClick={() => setTab(key)}
                  onKeyDown={(event) => {
                    const count = caseTabs.length;
                    const next = {
                      ArrowLeft: (index + count - 1) % count,
                      ArrowRight: (index + 1) % count,
                      Home: 0,
                      End: count - 1,
                    }[event.key];
                    if (next === undefined) return;
                    event.preventDefault();
                    setTab(caseTabs[next].key);
                    (
                      event.currentTarget.parentElement?.children[next] as
                        HTMLElement | undefined
                    )?.focus();
                  }}
                >
                  <Icon size={17} aria-hidden="true" /> {label}
                </button>
              ))}
            </div>
          )}
          <section
            id="case-panel-profile"
            role={session ? "tabpanel" : undefined}
            aria-labelledby={session ? "case-tab-profile" : undefined}
            tabIndex={session ? 0 : undefined}
            hidden={currentTab !== "profile"}
            className="doctor-case-panel"
          >
            <section className="doctor-panel doctor-summary">
              <h2>Tóm tắt ca</h2>
              <CaseFindings summary={summary} />
              {summary.uncertainties.length > 0 && (
                <>
                  <h3>Thông tin cần làm rõ</h3>
                  <ul>
                    {summary.uncertainties.map((value, index) => (
                      <li key={index}>{value}</li>
                    ))}
                  </ul>
                </>
              )}
              {session === null && (
                <button
                  type="button"
                  className="button button-primary"
                  disabled={busy}
                  onClick={accept}
                >
                  Nhận ca
                </button>
              )}
            </section>
            {active && <PatientHealthPanel id={id} caseId={caseId} />}
          </section>
          {session && (
            <section
              className="doctor-panel doctor-transcript doctor-case-panel"
              role="tabpanel"
              id="case-panel-chat"
              aria-labelledby="case-tab-chat"
              tabIndex={0}
              hidden={currentTab !== "chat"}
            >
              <div className="doctor-history">
                <ol
                  className="doctor-messages"
                  ref={transcript}
                  tabIndex={0}
                  aria-label="Lịch sử trao đổi"
                  onScroll={(event) => {
                    const list = event.currentTarget;
                    if (!list.clientHeight) return;
                    nearLatest.current =
                      list.scrollHeight - list.clientHeight - list.scrollTop <
                      64;
                    setCanJumpToLatest(!nearLatest.current);
                  }}
                >
                  {messages.map((message) => (
                    <li key={message.message_id} data-role={message.role}>
                      <div>
                        <strong>{roles[message.role]}</strong>
                        <time dateTime={message.timestamp}>
                          {doctorTime(message.timestamp)}
                        </time>
                      </div>
                      <p>{transcriptText(message)}</p>
                    </li>
                  ))}
                </ol>
                {canJumpToLatest && (
                  <button
                    className="button button-outline doctor-latest"
                    type="button"
                    onClick={() => {
                      const list = transcript.current;
                      if (!list) return;
                      nearLatest.current = true;
                      list.scrollTop = list.scrollHeight;
                      list.focus({ preventScroll: true });
                      setCanJumpToLatest(false);
                    }}
                  >
                    <ArrowDown size={15} aria-hidden="true" /> Về tin mới nhất
                  </button>
                )}
              </div>
              {active && (
                <div className="doctor-case-actions">
                  <form onSubmit={send}>
                    <label className="sr-only" htmlFor="doctor-message">
                      Tin nhắn cho người bệnh
                    </label>
                    <textarea
                      id="doctor-message"
                      rows={1}
                      placeholder="Nhập tin nhắn cho người bệnh…"
                      required
                      maxLength={10000}
                      value={text}
                      disabled={busy}
                      onChange={(event) => setText(event.target.value)}
                    />
                    <button
                      type="submit"
                      className="button button-primary button-small"
                      disabled={busy || !text.trim()}
                    >
                      <Send size={16} aria-hidden="true" /> Gửi tin nhắn
                    </button>
                  </form>
                </div>
              )}
            </section>
          )}
          {session && (
            <section
              role="tabpanel"
              id="case-panel-conclusion"
              aria-labelledby="case-tab-conclusion"
              tabIndex={0}
              hidden={currentTab !== "conclusion"}
              className="doctor-case-panel"
            >
              {item?.doctor_handoff && (
                <section className="doctor-panel doctor-handoff">
                  <div className="doctor-handoff-header">
                    <h2>
                      {active ? "Bàn giao trước đó" : "Bàn giao đã xác nhận"}
                    </h2>
                    <p className="muted">
                      {doctorTime(item.doctor_handoff.confirmed_at)} ·{" "}
                      {actions[item.doctor_handoff.action].label}
                    </p>
                  </div>
                  <HandoffNote content={item.doctor_handoff} />
                </section>
              )}
              {!draft && active && (
                <section className="doctor-panel doctor-handoff">
                  <h2>Kết luận và bàn giao</h2>
                  {canDraft ? (
                    <button
                      type="button"
                      className="button button-primary button-small"
                      disabled={busy}
                      onClick={prepare}
                    >
                      Duyệt bàn giao
                    </button>
                  ) : (
                    <p className="muted">
                      Gửi ít nhất một tin nhắn trước khi bàn giao.
                    </p>
                  )}
                </section>
              )}
              {!active && !item?.doctor_handoff && (
                <p className="doctor-empty">Ca này chưa có bản bàn giao.</p>
              )}
              {active && draft && (
                <section
                  className="doctor-panel doctor-handoff"
                  aria-labelledby="handoff-title"
                >
                  <h2 id="handoff-title">Duyệt bàn giao</h2>
                  <form key={draft.draft_id} onSubmit={handoff}>
                    <fieldset disabled={busy}>
                      <label>
                        Tóm tắt
                        <textarea
                          name="summary"
                          rows={5}
                          defaultValue={draft.content.summary}
                          required
                        />
                      </label>
                      <label>
                        Kết luận
                        <textarea
                          name="conclusion"
                          rows={2}
                          defaultValue={draft.content.conclusion ?? ""}
                        />
                      </label>
                      <label>
                        Hướng dẫn
                        <textarea
                          name="instructions"
                          rows={2}
                          defaultValue={draft.content.instructions ?? ""}
                        />
                      </label>
                      <label>
                        Theo dõi
                        <textarea
                          name="follow_up"
                          rows={2}
                          defaultValue={draft.content.follow_up ?? ""}
                        />
                      </label>
                      <label>
                        Hành động sau khi lưu
                        <select
                          value={action}
                          onChange={(event) =>
                            setAction(event.target.value as HandoffAction)
                          }
                        >
                          <option value="RETURN_TO_AI">
                            {actions.RETURN_TO_AI.label}
                          </option>
                          <option value="CLOSE_CASE">
                            {actions.CLOSE_CASE.label}
                          </option>
                        </select>
                      </label>
                    </fieldset>
                    {danger && (
                      <p className="muted">
                        Cảnh báo nguy hiểm của ca vẫn được giữ sau khi lưu.
                      </p>
                    )}
                    <div className="doctor-handoff-buttons">
                      <button
                        type="button"
                        className="button button-outline"
                        disabled={busy}
                        onClick={() => setDraft(undefined)}
                      >
                        Hủy duyệt
                      </button>
                      {stale ? (
                        <button
                          type="button"
                          className="button button-primary"
                          disabled={busy}
                          onClick={prepare}
                        >
                          Tạo bản nháp mới
                        </button>
                      ) : (
                        <button
                          type="submit"
                          className="button button-primary"
                          disabled={busy}
                        >
                          {actions[action].confirm}
                        </button>
                      )}
                    </div>
                  </form>
                </section>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );
}

function CaseFindings({ summary }: { summary: DoctorSummary }) {
  if (!summary.confirmed_findings.length) return <p>{summary.summary}</p>;
  const findings = summary.confirmed_findings.filter(
    (line) => !line.startsWith("Ghi nhận của bác sĩ lúc "),
  );
  if (!findings.length)
    return (
      <p className="muted">Chưa có dữ kiện để hiển thị trong tóm tắt ca.</p>
    );
  return (
    <dl className="doctor-findings">
      {findings.map((line, index) => {
        const separator = line.indexOf(": ");
        return (
          <div
            key={index}
            className={separator < 0 ? "doctor-finding-event" : undefined}
          >
            {separator < 0 ? (
              <>
                <dt className="sr-only">Diễn biến</dt>
                <dd>{line}</dd>
              </>
            ) : (
              <>
                <dt>{line.slice(0, separator)}</dt>
                <dd>{line.slice(separator + 2)}</dd>
              </>
            )}
          </div>
        );
      })}
    </dl>
  );
}

function HandoffNote({ content }: { content: HandoffContent }) {
  return (
    <dl className="doctor-handoff-note">
      {[
        ["Tóm tắt", content.summary],
        ["Kết luận", content.conclusion],
        ["Hướng dẫn", content.instructions],
        ["Theo dõi", content.follow_up],
      ].map(
        ([label, text]) =>
          text && (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{text}</dd>
            </div>
          ),
      )}
    </dl>
  );
}

function PatientHealthPanel({ id, caseId }: { id: string; caseId: string }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<DoctorHealthProfile>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    doctorApi
      .healthProfile(id, caseId, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setData(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });
    return () => controller.abort();
  }, [id, caseId, open]);
  const profile = data?.profile;
  return (
    <section
      className="doctor-panel health-panel"
      aria-labelledby="patient-health"
    >
      <h2 id="patient-health">Hồ sơ sức khỏe người bệnh</h2>
      <button
        type="button"
        className="button button-outline button-small"
        aria-expanded={open}
        aria-controls="patient-health-content"
        onClick={() => {
          setData(undefined);
          setFailed(false);
          setOpen((value) => !value);
        }}
      >
        {open ? "Ẩn hồ sơ sức khỏe" : "Xem hồ sơ sức khỏe"}
      </button>
      <div id="patient-health-content" hidden={!open}>
        {open && failed && (
          <p role="alert">
            Chưa tải được hồ sơ sức khỏe. Hãy mở lại để thử lại.
          </p>
        )}
        {open && !data && !failed && (
          <p role="status">Đang tải hồ sơ sức khỏe…</p>
        )}
        {open && data && (
          <>
            <h3>Thông tin người bệnh tự khai</h3>
            {profile ? (
              <dl className="health-fields">
                <dt>Họ và tên</dt>
                <dd>{profile.name}</dd>
                <dt>Ngày sinh</dt>
                <dd>
                  {profile.birth_date
                    ? dateLabel(profile.birth_date)
                    : "Chưa cung cấp"}
                </dd>
                <dt>Giới tính</dt>
                <dd>
                  {profile.sex
                    ? { female: "Nữ", male: "Nam", other: "Khác" }[profile.sex]
                    : "Chưa cung cấp"}
                </dd>
                <dt>Bệnh đã được chẩn đoán</dt>
                <dd>{profile.conditions || "Chưa cung cấp"}</dd>
                <dt>Dị ứng</dt>
                <dd>{profile.allergies || "Chưa cung cấp"}</dd>
                <dt>Thuốc đang dùng</dt>
                <dd>{profile.medications || "Chưa cung cấp"}</dd>
              </dl>
            ) : (
              <p className="muted">Người bệnh chưa cập nhật hồ sơ.</p>
            )}
            <h3>Đánh giá đã lưu trong các hội thoại gần đây</h3>
            <HealthHistory visits={data.recent_visits} />
          </>
        )}
      </div>
    </section>
  );
}
