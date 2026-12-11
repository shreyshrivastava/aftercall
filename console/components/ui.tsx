import Link from "next/link";
import type { Priority } from "@/lib/api";

const SLA: Record<Priority, string> = { P1: "5 min", P2: "60 min", P3: "24 h" };
const PRIORITY_STYLE: Record<Priority, string> = {
  P1: "bg-p1 text-white border-p1",
  P2: "bg-p2/15 text-ink border-p2",
  P3: "bg-p3 text-white border-p3",
};
const RISK_LABEL: Record<string, string> = {
  emergency: "Emergency",
  mental_health_crisis: "Mental health crisis",
  safeguarding: "Safeguarding",
  urgent: "Urgent",
  none: "No red flag",
};
const RISK_PRIORITY: Record<string, Priority | null> = {
  emergency: "P1",
  mental_health_crisis: "P1",
  safeguarding: "P2",
  urgent: "P2",
  none: null,
};

export function PriorityBadge({ priority }: { priority: Priority }) {
  return (
    <span className={`inline-block rounded border px-2 py-0.5 text-sm font-semibold tabular-nums ${PRIORITY_STYLE[priority]}`}>
      {priority} · {SLA[priority]}
    </span>
  );
}

export function RiskTag({ risk }: { risk: string }) {
  const p = RISK_PRIORITY[risk];
  const style = p ? PRIORITY_STYLE[p] : "bg-surface text-muted border-border";
  return (
    <span className={`inline-block rounded border px-2 py-0.5 text-sm font-semibold ${style}`}>
      {RISK_LABEL[risk] ?? risk}
    </span>
  );
}

export function SlaTimer({ dueBy, now, claimed }: { dueBy: string; now: number; claimed?: boolean }) {
  const mins = Math.round((new Date(dueBy).getTime() - now) / 60000);
  const abs = Math.abs(mins);
  const span = abs >= 120 ? `${Math.round(abs / 60)} h` : `${abs} min`;
  const time = new Date(dueBy).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });
  if (claimed) return <span className="text-sm text-muted">Claimed</span>;
  return (
    <span className={`tabular-nums ${mins < 0 ? "font-bold text-p1" : ""}`}>
      {mins < 0 ? `Overdue by ${span}` : `Due in ${span}`}{" "}
      <span className="text-sm text-muted">
        (<time dateTime={dueBy}>{time}</time>)
      </span>
    </span>
  );
}

export function Card({ title, children, className = "" }: { title?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-card border border-border bg-surface p-6 ${className}`}>
      {title && <h2 className="mb-4 text-xl font-bold">{title}</h2>}
      {children}
    </section>
  );
}

export function StatCard({ label, value, context }: { label: string; value: number | string; context?: string }) {
  return (
    <div className="rounded-card border border-border bg-surface p-5">
      <p className="text-sm font-semibold text-muted">{label}</p>
      <p className="mt-2 text-3xl font-bold tabular-nums">{value}</p>
      {context && <p className="mt-1 text-sm text-muted">{context}</p>}
    </div>
  );
}

/** Initials in a circle. Decorative: the name is always written next to it. */
export function Avatar({ name, tone = "patient" }: { name: string; tone?: "patient" | "agent" }) {
  const initials = name.split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  const style = tone === "agent" ? "bg-brand text-white" : "bg-agent text-brand-dark";
  return (
    <span aria-hidden="true" className={`grid size-9 shrink-0 place-items-center rounded-full text-sm font-bold ${style}`}>
      {initials}
    </span>
  );
}

export function EmptyState({ children }: { children: React.ReactNode }) {
  return <p className="py-6 text-muted">{children}</p>;
}

export function PageTitle({ children, lede }: { children: React.ReactNode; lede?: string }) {
  return (
    <div className="mb-8">
      <h1 className="text-[28px] leading-9 font-bold">{children}</h1>
      {lede && <p className="mt-2 max-w-3xl text-muted">{lede}</p>}
    </div>
  );
}

export function TextLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link href={href} className="font-semibold text-brand underline underline-offset-2 hover:text-brand-dark">
      {children}
    </Link>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <p role="status" className="py-6 text-muted">
      Loading {label}…
    </p>
  );
}

export function Patient({ name, nhsLast3 }: { name: string; nhsLast3: string }) {
  return (
    <>
      {name} <span className="text-sm text-muted">NHS no. ending {nhsLast3}</span>
    </>
  );
}
