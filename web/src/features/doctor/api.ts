import { api } from "../../lib/api-client";
import type {
  ClinicalCase,
  Consultation,
  Message,
  Session,
} from "../chatbot/api";
import type { HealthInformation, HealthVisit } from "../profile/HealthHistory";

export type DoctorHealthProfile = {
  profile: HealthInformation | null;
  recent_visits: HealthVisit[];
};

export const doctorHome = "/khong-gian-bac-si";
type PatientBrief = { name: string | null; age: number | null };
export function patientLabel(patient?: PatientBrief, age = patient?.age) {
  return (
    (patient?.name || "Người bệnh") + (age == null ? "" : ` · ${age} tuổi`)
  );
}
export type QueueStatus = "PENDING" | "ACCEPTED" | "RESOLVED";
export type Notice = {
  conversation_id: string;
  case_id: string;
  patient_id: string;
  message_id: string;
  created_at: string;
  accepted_at: string | null;
  resolved_at: string | null;
  doctor_id: string | null;
  reason: "USER_REQUEST" | "DANGER" | "CLINICAL_REVIEW";
  status: QueueStatus;
  patient?: PatientBrief;
};
export type DoctorSummary = Consultation & {
  confirmed_findings: string[];
  uncertainties: string[];
  risk_level: string | null;
  patient?: PatientBrief;
};
export type HandoffAction = "RETURN_TO_AI" | "CLOSE_CASE" | "CLEAR_DANGER";
export type HandoffContent = {
  summary: string;
  conclusion: string | null;
  instructions: string | null;
  follow_up: string | null;
};
type CaseDetails = ClinicalCase & {
  active_doctor_id: string | null;
  risk_assessment: { level: string; danger_signs: string[] };
  doctor_handoff:
    (HandoffContent & { action: HandoffAction; confirmed_at: string }) | null;
};
export type DoctorSession = Omit<Session, "conversation"> & {
  conversation: Omit<Session["conversation"], "clinical_state"> & {
    clinical_state: {
      current_case_id: string | null;
      cases: CaseDetails[];
      patient_info?: { age: number | null };
    };
  };
};
const base = (id: string) => "/doctor/conversations/" + encodeURIComponent(id);
const casePath = (id: string, caseId: string) =>
  base(id) + "/cases/" + encodeURIComponent(caseId);

export const doctorApi = {
  queue: (status: QueueStatus, offset: number, signal: AbortSignal) =>
    api<{ items: Notice[]; total: number }>(
      "/doctor/notifications?" +
        new URLSearchParams({
          status,
          offset: String(offset),
          limit: "20",
        }),
      undefined,
      signal,
    ),
  load: (id: string, caseId: string, signal?: AbortSignal) =>
    api<DoctorSession>(
      base(id) + "?" + new URLSearchParams({ case_id: caseId }),
      undefined,
      signal,
    ),
  summary: (id: string, caseId: string, signal: AbortSignal) =>
    api<DoctorSummary>(casePath(id, caseId) + "/summary", undefined, signal),
  healthProfile: (id: string, caseId: string, signal: AbortSignal) =>
    api<DoctorHealthProfile>(
      casePath(id, caseId) + "/health-profile",
      undefined,
      signal,
    ),
  accept: (id: string, caseId: string, signal?: AbortSignal) =>
    api<DoctorSession>(casePath(id, caseId) + "/accept", {}, signal),
  clearDanger: (id: string, caseId: string, latestMessageId: string | null) =>
    api<DoctorSession>(casePath(id, caseId) + "/clear-danger", {
      latest_message_id: latestMessageId,
    }),
  send: (
    id: string,
    caseId: string,
    body: { message_id: string; content: string },
  ) => api<Message>(casePath(id, caseId) + "/messages", body),
  draft: (id: string, caseId: string) =>
    api<{ draft_id: string; content: HandoffContent }>(
      casePath(id, caseId) + "/handoff-draft",
      {},
    ),
  handoff: (
    id: string,
    caseId: string,
    draft_id: string,
    action: HandoffAction,
    content: HandoffContent,
  ) =>
    api<DoctorSession>(casePath(id, caseId) + "/handoff", {
      draft_id,
      action,
      content,
    }),
};
const timeFormat = new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "Asia/Ho_Chi_Minh",
});
export const doctorTime = (value: string) => timeFormat.format(new Date(value));
