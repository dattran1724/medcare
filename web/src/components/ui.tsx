import type { ReactNode } from "react";
import { ArrowUpRight, Plus } from "lucide-react";
import { Link } from "react-router-dom";

export function Logo() {
  return (
    <Link to="/" className="logo" aria-label="MedCare — Trang chủ">
      <span className="logo-symbol">
        <Plus size={25} strokeWidth={3} aria-hidden="true" />
      </span>
      <span>
        med<span className="logo-care">care</span>
        <small>Phòng khám đa khoa</small>
      </span>
    </Link>
  );
}
export function PageHeading({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {children}
    </div>
  );
}
export function SectionHeading({
  title,
  description,
  to,
  linkText,
}: {
  title: string;
  description?: string;
  to?: string;
  linkText?: string;
}) {
  return (
    <div className="section-heading">
      <div>
        <h2>{title}</h2>
        {description ? <p>{description}</p> : null}
      </div>
      {to ? (
        <Link className="text-link" to={to}>
          {linkText || "Xem tất cả"}
          <ArrowUpRight size={17} aria-hidden="true" />
        </Link>
      ) : null}
    </div>
  );
}
export function DemoNote({ children }: { children: ReactNode }) {
  return <p className="demo-note">{children}</p>;
}
export function EmptyState({
  icon,
  title,
  children,
}: {
  icon: ReactNode;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="empty-state">
      {icon}
      <h2>{title}</h2>
      {children}
    </div>
  );
}
