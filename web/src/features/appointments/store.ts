import { api } from "../../lib/api-client";

export const statusLabels = {
  PENDING: "Chờ xác nhận",
  CONFIRMED: "Đã xác nhận",
  CANCELLED: "Đã hủy",
  EXPIRED: "Hết hạn xác nhận",
};
export type Status = keyof typeof statusLabels;
export type Appointment = {
  id: string;
  code?: string;
  confirmation_deadline?: string;
  clinic_location?: string | null;
  consultation_fee?: number | null;
  specialty?: string;
  doctor_id?: string;
  name: string;
  phone: string;
  specialty_name: string;
  doctor_name: string;
  date: string;
  time: string;
  reason: string;
  status: Status;
  is_demo?: boolean;
};
export type Page = { items: Appointment[]; total: number };
export const appointmentsApi = {
  list: (status: string, offset: number, signal: AbortSignal) => {
    const query = new URLSearchParams({ offset: String(offset), limit: "20" });
    if (status) query.set("status", status);
    return api<Page>("/appointments?" + query, undefined, signal);
  },
  availability: (
    date: string,
    specialty: string,
    doctor: string,
    signal: AbortSignal,
  ) => {
    const query = new URLSearchParams({ date, specialty });
    if (doctor) query.set("doctor", doctor);
    return api<{ times: string[] }>(
      "/appointments/availability?" + query,
      undefined,
      signal,
    );
  },
  next: (specialty: string, doctor: string, signal: AbortSignal) => {
    const query = new URLSearchParams({ specialty, doctor });
    return api<{ date: string | null }>(
      "/appointments/next?" + query,
      undefined,
      signal,
    );
  },
  reschedule: (item: Appointment, date: string, time: string) =>
    api<Appointment>(
      "/appointments/" + encodeURIComponent(item.id) + "/reschedule",
      {
        date,
        time,
        previous_date: item.date,
        previous_time: item.time,
      },
    ),
  book: (body: {
    request_id: string;
    date: string;
    time: string;
    specialty: string;
    doctor: string | null;
    name: string;
    phone: string;
    reason: string;
    demo?: boolean;
  }) => api<Appointment>("/appointments", body),
  change: (id: string, action: "confirm" | "cancel") =>
    api<Appointment>(`/appointments/${encodeURIComponent(id)}/${action}`, {}),
};
const clinicDate = new Intl.DateTimeFormat("sv-SE", {
  dateStyle: "short",
  timeZone: "Asia/Ho_Chi_Minh",
});
const clinicTime = new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "Asia/Ho_Chi_Minh",
});

export const confirmationDateLabel = (deadline: string) =>
  clinicTime.format(new Date(deadline));

export const localDate = (date = new Date()) => clinicDate.format(date);
