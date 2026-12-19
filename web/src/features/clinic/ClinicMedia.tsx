import { Apple, BookOpen, Footprints, Hand, UserRound } from "lucide-react";
import type { Article, Doctor } from "./catalog";

export function DoctorPortrait({ doctor }: { doctor: Doctor }) {
  const portrait =
    doctor.portrait_url ??
    ((doctor.is_sample || doctor.sample_profile_id) && doctor.portrait
      ? `/clinician-${doctor.portrait}.jpg`
      : null);
  return portrait ? (
    <img src={portrait} alt="" loading="lazy" referrerPolicy="no-referrer" />
  ) : (
    <span className="doctor-image-placeholder">
      <UserRound size={52} aria-hidden="true" />
    </span>
  );
}

const guideArtwork = new Map([
  ["Dinh dưỡng", { Icon: Apple, tone: "green" }],
  ["Vận động", { Icon: Footprints, tone: "blue" }],
  ["Phòng bệnh", { Icon: Hand, tone: "amber" }],
]);

export function ArticleCover({ article }: { article: Article }) {
  if (article.id === "chuan-bi-buoi-kham") {
    return (
      <img
        className="guide-cover"
        src="/article-prepare.jpg"
        alt=""
        width="800"
        height="480"
        loading="lazy"
      />
    );
  }
  const { Icon, tone } = guideArtwork.get(article.category) || {
    Icon: BookOpen,
    tone: "green",
  };
  return (
    <span className="guide-cover" data-tone={tone} aria-hidden="true">
      <Icon size={56} strokeWidth={1.25} />
    </span>
  );
}
