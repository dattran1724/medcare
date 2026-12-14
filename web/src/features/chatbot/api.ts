import { api } from "../../lib/api-client";

export type Message = {
  message_id: string;
  role: "USER" | "AI" | "DOCTOR" | "SYSTEM";
  content: string;
  timestamp: string;
};
export type ClinicalCase = {
  case_id: string;
  chief_complaint: string | null;
  response_mode: string;
  risk_assessment: { level: string };
  workflow: { status: string; next_action: string | null };
};
export type Session = {
  conversation: {
    conversation_id: string;
    patient_id: string;
    messages: Message[];
    clinical_state: { current_case_id: string | null; cases: ClinicalCase[] };
  };
  risk_by_case?: Record<string, { result: string | null }>;
  unbound_risk?: { result: string | null } | null;
};
export type TurnResult = {
  session: Session;
  output: {
    status: string;
    response_text: string | null;
    next_action: string | null;
    risk?: { result: string | null };
    error?: { message: string } | null;
  };
  processing_errors: {
    stage: string;
    code: string;
    message: string;
    retryable: boolean;
  }[];
  user_notice: string | null;
};
export type Consultation = {
  status: string;
  purpose: "USER_CONCLUSION" | "DOCTOR_SUMMARY";
  draft_response: string | null;
  summary: string | null;
  doctor_reason: string | null;
  safety_check?: { decision: string } | null;
  rag_sources: {
    chunk_id: string;
    source: string;
    pages: number[];
    heading_path: string[];
  }[];
};

export const chatApi = {
  list: (offset: number, signal?: AbortSignal) =>
    api<{ items: { id: string; title: string }[]; total: number }>(
      `/conversations?offset=${offset}&limit=20`,
      undefined,
      signal,
    ),
  create: () => api<Session>("/conversations", {}),
  load: (id: string, signal?: AbortSignal) =>
    api<Session>(`/conversations/${encodeURIComponent(id)}`, undefined, signal),
  send: (id: string, messageId: string, content: string) =>
    api<TurnResult>(`/conversations/${encodeURIComponent(id)}/messages`, {
      message_id: messageId,
      content,
    }),
  retry: (id: string, messageId: string, retryId: string) =>
    api<TurnResult>(
      `/conversations/${encodeURIComponent(id)}/messages/${encodeURIComponent(messageId)}/retry`,
      { retry_id: retryId },
    ),
  consult: (id: string) =>
    api<Consultation>(
      `/conversations/${encodeURIComponent(id)}/consultation`,
      {},
    ),
};
