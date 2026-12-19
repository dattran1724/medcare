import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowUp,
  BookOpen,
  Check,
  ChevronRight,
  FileText,
  LoaderCircle,
  MessageCircle,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import {
  chatApi,
  type Consultation,
  type Message,
  type Session,
  type TurnResult,
} from "./api";

type SavedChat = { id: string; title: string };
type Pending = {
  messageId: string;
  content: string;
  mode: "send" | "retry";
  retryId?: string;
};
const doctorRequest = "Tôi muốn gặp bác sĩ để tư vấn.";
const starters = [
  "Tôi muốn trao đổi về triệu chứng đang gặp.",
  doctorRequest,
  "Tôi cần chuẩn bị gì trước khi đi khám?",
];
const timeLabel = (value: string) =>
  new Intl.DateTimeFormat("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));

export default function ChatPage() {
  const [params, setParams] = useSearchParams();
  const id = params.get("id");
  const [saved, setSaved] = useState<SavedChat[]>([]);
  const [historyOffset, setHistoryOffset] = useState(0);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyRevision, setHistoryRevision] = useState(0);
  const [historyError, setHistoryError] = useState(false);
  const [session, setSession] = useState<Session | null>(null);
  const [consultation, setConsultation] = useState<Consultation | null>(null);
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState<Pending | null>(null);
  const [nextAction, setNextAction] = useState<string | null>(null);
  const [riskActive, setRiskActive] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const lock = useRef(false);
  const messages = session?.conversation.messages || [];
  const cases = session?.conversation.clinical_state.cases || [];
  const currentCase = cases.find(
    (item) =>
      item.case_id === session?.conversation.clinical_state.current_case_id,
  );
  const doctorActive = currentCase?.response_mode === "DOCTOR_ACTIVE";
  const danger =
    !doctorActive &&
    (riskActive ||
      cases.some((item) => item.risk_assessment.level === "DANGEROUS") ||
      Object.values(session?.risk_by_case || {}).some(
        (item) => item.result === "DANGEROUS",
      ) ||
      session?.unbound_risk?.result === "DANGEROUS");
  const doctorWaiting = cases.some(
    (item) => item.workflow.status === "WAITING_DOCTOR",
  );

  useEffect(() => {
    const controller = new AbortController();
    setHistoryError(false);
    chatApi
      .list(historyOffset, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          setSaved(result.items);
          setHistoryTotal(result.total);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setHistoryError(true);
      });
    return () => controller.abort();
  }, [historyOffset, historyRevision]);
  const needsConsultation =
    !doctorActive &&
    !doctorWaiting &&
    (nextAction === "PASS_TO_AGENT_2" ||
      currentCase?.workflow.status === "WAITING_AGENT_2");

  useEffect(() => {
    if (id && session?.conversation.conversation_id === id) return;
    const controller = new AbortController();
    setError("");
    setPending(null);
    setConsultation(null);
    setNextAction(null);
    setRiskActive(false);
    setSession(null);
    if (!id) {
      setLoading(false);
      return () => controller.abort();
    }
    setLoading(true);
    chatApi
      .load(id, controller.signal)
      .then((value) => {
        if (controller.signal.aborted) return;
        setSession(value);
        const last = value.conversation.messages.at(-1);
        const state = value.conversation.clinical_state;
        const activeDoctor = state.cases.some(
          (item) =>
            item.case_id === state.current_case_id &&
            item.response_mode === "DOCTOR_ACTIVE",
        );
        if (last?.role === "USER" && !activeDoctor) {
          setPending({
            messageId: last.message_id,
            content: last.content,
            mode: "retry",
          });
          setError(
            "Tin nhắn cuối chưa có phản hồi. Hãy thử xử lý lại lượt này.",
          );
        }
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError((cause as Error).message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [id]);

  useEffect(() => {
    if (
      !id ||
      busy ||
      loading ||
      session?.conversation.conversation_id !== id ||
      (!doctorWaiting && !doctorActive)
    )
      return;
    const controller = new AbortController();
    let running = false;
    async function refresh() {
      if (!id || running || lock.current || document.hidden) return;
      running = true;
      try {
        const value = await chatApi.load(id, controller.signal);
        if (controller.signal.aborted || lock.current) return;
        const state = value.conversation.clinical_state;
        const activeDoctor = state.cases.some(
          (item) =>
            item.case_id === state.current_case_id &&
            item.response_mode === "DOCTOR_ACTIVE",
        );
        setSession(value);
        setNextAction(null);
        if (doctorActive && !activeDoctor) setRiskActive(false);
        if (activeDoctor && !doctorActive) {
          setPending(null);
          setError("");
        }
      } catch {
        // Keep the last confirmed state and retry on the next poll.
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
  }, [
    id,
    session?.conversation.conversation_id,
    busy,
    loading,
    doctorWaiting,
    doctorActive,
  ]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "nearest" });
  }, [messages.length, busy, consultation]);

  function accept(result: TurnResult, original: Pending) {
    setSession(result.session);
    setNextAction(result.output.next_action);
    if (result.output.risk?.result === "DANGEROUS") setRiskActive(true);
    const handedOff =
      result.output.status === "COMPLETED" &&
      (result.output.next_action === "HANDOFF_DOCTOR" ||
        result.output.next_action === "EMERGENCY") &&
      result.session.conversation.clinical_state.cases.some(
        (item) => item.workflow.status === "WAITING_DOCTOR",
      );
    if (
      !handedOff &&
      result.output.status !== "NO_REPLY" &&
      (result.processing_errors.length || result.output.status === "FAILED")
    ) {
      setPending({ ...original, mode: "retry", retryId: undefined });
      setError(
        result.user_notice ||
          result.output.error?.message ||
          "Chưa xử lý xong tin nhắn. Hãy thử lại lượt này.",
      );
    } else {
      setPending(null);
      setError("");
    }
  }
  async function send(content: string) {
    if (
      lock.current ||
      pending ||
      !content.trim() ||
      loading ||
      needsConsultation
    )
      return;
    lock.current = true;
    setBusy(true);
    setError("");
    let active = session;
    const original: Pending = {
      messageId: `web_${crypto.randomUUID()}`,
      content: content.trim(),
      mode: "send",
    };
    try {
      if (!active) {
        active = await chatApi.create();
        // Replace the URL only after this request completes to avoid a parallel history load.
        setSession(active);
      }
      setText("");
      const result = await chatApi.send(
        active.conversation.conversation_id,
        original.messageId,
        original.content,
      );
      accept(result, original);
      setHistoryOffset(0);
      setHistoryRevision((value) => value + 1);
      if (!id)
        setParams(
          { id: active.conversation.conversation_id },
          { replace: true },
        );
    } catch (cause) {
      setError((cause as Error).message);
      if (active) {
        setSession(active);
        setPending(original);
      }
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  async function retry() {
    if (!session || !pending || lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    const retryRequest = {
      ...pending,
      retryId: pending.retryId || `retry_${crypto.randomUUID()}`,
    };
    setPending(retryRequest);
    try {
      const result =
        retryRequest.mode === "send"
          ? await chatApi.send(
              session.conversation.conversation_id,
              retryRequest.messageId,
              retryRequest.content,
            )
          : await chatApi.retry(
              session.conversation.conversation_id,
              retryRequest.messageId,
              retryRequest.retryId,
            );
      accept(result, retryRequest);
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  async function consult() {
    if (!session || lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      const result = await chatApi.consult(
        session.conversation.conversation_id,
      );
      setConsultation(result);
      setSession(await chatApi.load(session.conversation.conversation_id));
      setNextAction(null);
      if (result.status === "FAILED")
        setError("Chưa tổng hợp được kết quả. Hãy thử lại sau.");
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    void send(text);
  }
  const blocked =
    busy || loading || !!pending || !!needsConsultation || (!!id && !session);
  return (
    <div className="container chat-page">
      <div className="chat-page-heading">
        <div>
          <span className="feature-label">
            <Sparkles size={15} aria-hidden="true" /> Trợ lý sức khỏe
          </span>
          <h1>Một cuộc trò chuyện, thêm sự an tâm.</h1>
        </div>
        <span className="badge">
          <ShieldCheck size={14} aria-hidden="true" /> Kết nối API thực
        </span>
      </div>
      <div className="chat-layout">
        <aside className="chat-sidebar">
          <button
            className="button button-outline"
            disabled={busy}
            onClick={() => {
              setParams({});
              setText("");
            }}
          >
            <Plus size={17} aria-hidden="true" /> Hội thoại mới
          </button>
          <h2>Hội thoại trong phiên</h2>
          {saved.length ? (
            saved.map((item) => (
              <button
                disabled={busy}
                key={item.id}
                className={`history-item ${id === item.id ? "active" : ""}`}
                onClick={() => setParams({ id: item.id })}
              >
                <MessageCircle size={17} aria-hidden="true" />
                <span>{item.title}</span>
              </button>
            ))
          ) : (
            <p className="small muted">
              Cuộc trò chuyện của bạn sẽ xuất hiện ở đây.
            </p>
          )}
          {historyError && (
            <button
              type="button"
              className="text-link"
              onClick={() => setHistoryRevision((value) => value + 1)}
            >
              Tải lại danh sách hội thoại
            </button>
          )}
          {historyTotal > 20 && (
            <div className="button-row">
              <button
                type="button"
                disabled={!historyOffset}
                onClick={() => setHistoryOffset(historyOffset - 20)}
              >
                Trang trước
              </button>
              <button
                type="button"
                disabled={historyOffset + 20 >= historyTotal}
                onClick={() => setHistoryOffset(historyOffset + 20)}
              >
                Trang sau
              </button>
            </div>
          )}
          <div className="sidebar-bottom">
            <BookOpen size={20} aria-hidden="true" />
            <p>
              AI giúp ghi nhận và tổng hợp thông tin, không thay thế bác sĩ.
            </p>
          </div>
        </aside>
        <section className="chat-main" aria-label="Hội thoại tư vấn">
          <header className="chat-header">
            <span className="ai-avatar">
              <Sparkles size={23} aria-hidden="true" />
            </span>
            <div>
              <strong>Medcare AI</strong>
              <span>
                {busy
                  ? "Đang xử lý thông tin…"
                  : doctorActive
                    ? "Bác sĩ đang xử lý ca"
                    : doctorWaiting
                      ? "Ca đang chờ bác sĩ"
                      : "Sẵn sàng lắng nghe bạn"}
              </span>
            </div>
            <button
              disabled={blocked}
              className="button button-outline button-small"
              onClick={() => void send(doctorRequest)}
            >
              <Stethoscope size={16} aria-hidden="true" /> Gặp bác sĩ
            </button>
          </header>
          {danger ? (
            <div className="danger-banner" role="alert">
              <AlertTriangle size={23} aria-hidden="true" />
              <div>
                <strong>
                  Có dấu hiệu nguy hiểm — cần thăm khám trực tiếp.
                </strong>
                <p>
                  Hãy đến cơ sở y tế để được đánh giá. Trò chuyện với AI không
                  thay thế việc khám trực tiếp. Cảnh báo chỉ được bác sĩ tắt.
                </p>
              </div>
            </div>
          ) : null}
          {doctorActive ? (
            <div className="waiting-banner">
              Bác sĩ đang phụ trách ca này. Bạn có thể nhắn trực tiếp cho bác sĩ
              tại đây.
            </div>
          ) : doctorWaiting ? (
            <div className="waiting-banner">
              Yêu cầu đã vào hàng đợi của bác sĩ. Bạn vẫn có thể bổ sung thông
              tin cho AI trong lúc chờ.
            </div>
          ) : null}
          <div
            className="message-area"
            role="log"
            aria-label="Tin nhắn"
            aria-relevant="additions text"
          >
            {loading ? <p role="status">Đang tải hội thoại…</p> : null}
            {!messages.length && !loading ? (
              <div className="chat-welcome">
                <span className="welcome-symbol">
                  <HeartSymbol />
                </span>
                <h2>Chào bạn, Medcare có thể giúp gì?</h2>
                <p>
                  Chia sẻ điều bạn đang gặp phải. Trợ lý sẽ hỏi thêm để hiểu rõ
                  thông tin trước khi tổng hợp.
                </p>
                <div className="starter-grid">
                  {starters.map((starter) => (
                    <button
                      key={starter}
                      type="button"
                      disabled={blocked}
                      onClick={() => void send(starter)}
                    >
                      {starter}
                      <ChevronRight size={16} aria-hidden="true" />
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
            {messages.map((message) => (
              <ChatMessage
                key={message.message_id}
                message={message}
                danger={danger}
              />
            ))}
            {consultation ? (
              <div className="consultation-result">
                <span className="badge">
                  <FileText size={14} aria-hidden="true" />{" "}
                  {consultation.purpose === "DOCTOR_SUMMARY"
                    ? "Thông tin chuyển bác sĩ"
                    : "Kết quả đánh giá"}
                </span>
                {consultation.status === "HANDOFF_DOCTOR" ? (
                  <p>Cần bác sĩ đánh giá thêm. {consultation.summary}</p>
                ) : consultation.status === "NEED_MORE_INFO" ? (
                  <p>
                    Trợ lý cần bổ sung thông tin. Hãy trả lời câu hỏi mới trong
                    hội thoại.
                  </p>
                ) : consultation.safety_check?.decision === "PASS" ? (
                  <p>Kết quả đã qua bước kiểm tra của hệ thống.</p>
                ) : (
                  <p>Kết quả chưa được xác nhận qua bước kiểm tra an toàn.</p>
                )}
                {consultation.rag_sources.length ? (
                  <details>
                    <summary>
                      Nguồn tài liệu ({consultation.rag_sources.length})
                    </summary>
                    {consultation.rag_sources.map((source) => (
                      <div className="source-item" key={source.chunk_id}>
                        <strong>{source.source}</strong>
                        {source.pages.length ? (
                          <span>Trang {source.pages.join(", ")}</span>
                        ) : null}
                        <small>{source.heading_path.join(" / ")}</small>
                      </div>
                    ))}
                  </details>
                ) : null}
              </div>
            ) : null}
            {busy ? (
              <p className="thinking" role="status">
                <LoaderCircle size={17} className="spin" aria-hidden="true" />{" "}
                Medcare đang xử lý, vui lòng chờ…
              </p>
            ) : null}
            <div ref={bottom} />
          </div>
          <div className="chat-feedback" aria-live="polite">
            {error ? (
              <div className="error-note">
                <span>{error}</span>
                {pending ? (
                  <button
                    className="text-link"
                    disabled={busy}
                    onClick={() => void retry()}
                  >
                    <RefreshCw size={15} aria-hidden="true" /> Thử xử lý lại
                    lượt này
                  </button>
                ) : (
                  <button
                    className="text-link"
                    onClick={() => window.location.reload()}
                  >
                    Tải lại hội thoại
                  </button>
                )}
              </div>
            ) : null}
            {needsConsultation && !pending ? (
              <button
                disabled={busy}
                className="button button-primary"
                onClick={() => void consult()}
              >
                <Check size={16} aria-hidden="true" /> Tổng hợp thông tin & đánh
                giá
              </button>
            ) : null}
          </div>
          <form className="chat-composer" onSubmit={submit}>
            <label className="sr-only" htmlFor="chat-input">
              Tin nhắn cho Medcare
            </label>
            <textarea
              id="chat-input"
              name="message"
              value={text}
              onChange={(event) => setText(event.target.value)}
              disabled={blocked}
              rows={2}
              maxLength={10000}
              placeholder={
                doctorActive
                  ? "Nhắn tin cho bác sĩ…"
                  : "Chia sẻ triệu chứng hoặc câu hỏi của bạn…"
              }
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();
                  if (!blocked) void send(text);
                }
              }}
            />
            <button
              type="submit"
              className="send-button"
              disabled={blocked || !text.trim()}
              aria-label="Gửi tin nhắn"
            >
              {busy ? (
                <LoaderCircle size={20} className="spin" aria-hidden="true" />
              ) : (
                <ArrowUp size={22} aria-hidden="true" />
              )}
            </button>
          </form>
          <p className="composer-note">
            Thông tin từ AI cần được cân nhắc cùng đánh giá của bác sĩ.
          </p>
        </section>
      </div>
    </div>
  );
}

function HeartSymbol() {
  return <MessageCircle size={31} strokeWidth={1.6} aria-hidden="true" />;
}
function ChatMessage({
  message,
  danger,
}: {
  message: Message;
  danger: boolean;
}) {
  return (
    <article className={`message message-${message.role.toLowerCase()}`}>
      <div className="message-byline">
        <span>
          {message.role === "USER"
            ? "Bạn"
            : message.role === "DOCTOR"
              ? "Bác sĩ"
              : message.role === "SYSTEM"
                ? "Hệ thống"
                : "Medcare AI"}
        </span>
        <time dateTime={message.timestamp}>{timeLabel(message.timestamp)}</time>
      </div>
      <div className="message-bubble">
        {danger && message.role === "AI" ? (
          <p className="message-danger">
            <AlertTriangle size={15} aria-hidden="true" /> Bạn đang có dấu hiệu
            nguy hiểm, cần đến cơ sở y tế để thăm khám trực tiếp.
          </p>
        ) : null}
        <p>{message.content}</p>
      </div>
    </article>
  );
}
