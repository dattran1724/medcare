import { readSession, writeSession } from "../../lib/storage";

export type Appointment = {
  id: string;
  name: string;
  phone: string;
  specialty: string;
  doctor: string;
  date: string;
  time: string;
  reason: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
};
export const getAppointments = () =>
  readSession<Appointment[]>("appointments", []);
export function saveAppointments(appointments: Appointment[]) {
  writeSession("appointments", appointments);
}
export function localDate(date = new Date()) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}
export const slots = [
  "08:00",
  "08:30",
  "09:00",
  "09:30",
  "10:00",
  "10:30",
  "14:00",
  "14:30",
  "15:00",
  "15:30",
];
export function canBook(date: string, time: string) {
  const value = new Date(`${date}T${time || "23:59"}:00`);
  const end = new Date();
  end.setDate(end.getDate() + 30);
  end.setHours(23, 59, 59);
  return (
    Number.isFinite(value.getTime()) &&
    value > new Date() &&
    value <= end &&
    value.getDay() !== 0
  );
}
