import { useEffect, useState } from "react";
import { confirmationDateLabel } from "./store";

function durationLabel(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return [hours, minutes, seconds % 60]
    .map((part) => String(part).padStart(2, "0"))
    .join(":");
}

export function ConfirmationCountdown({ deadline }: { deadline: string }) {
  const end = Date.parse(deadline);
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!Number.isFinite(end)) return;
    const update = () => {
      const current = Date.now();
      setNow(current);
      return current;
    };
    if (update() >= end) return;
    const timer = window.setInterval(() => {
      if (update() >= end) window.clearInterval(timer);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [end]);

  if (!Number.isFinite(end)) return null;
  const seconds = Math.ceil((end - now) / 1000);
  return (
    <>
      <span>
        Hạn xác nhận:{" "}
        <time dateTime={deadline}>{confirmationDateLabel(deadline)}</time>
      </span>
      {" · "}
      <strong role="timer">
        {seconds > 0 ? "Còn " + durationLabel(seconds) : "Đã hết thời gian chờ"}
      </strong>
    </>
  );
}
