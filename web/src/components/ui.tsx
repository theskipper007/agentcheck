import type { ReactNode } from "react";
import { Link } from "react-router-dom";

export type Status = "pass" | "warn" | "fail" | "neutral";

const statusStyle: Record<Status, string> = {
  pass: "bg-pass-soft text-pass",
  warn: "bg-warn-soft text-warn",
  fail: "bg-fail-soft text-fail",
  neutral: "bg-sunken text-ink-2",
};

export function StatusIcon({ status, className = "" }: { status: Status; className?: string }) {
  const common = { width: 12, height: 12, viewBox: "0 0 12 12", "aria-hidden": true, className } as const;
  if (status === "pass")
    return (
      <svg {...common}>
        <path d="M2.5 6.2 5 8.6l4.5-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  if (status === "fail")
    return (
      <svg {...common}>
        <path d="M3 3l6 6M9 3l-6 6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
    );
  if (status === "warn")
    return (
      <svg {...common}>
        <path d="M6 2.5v4.2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        <circle cx="6" cy="9.2" r="1" fill="currentColor" />
      </svg>
    );
  return (
    <svg {...common}>
      <circle cx="6" cy="6" r="2.5" fill="currentColor" />
    </svg>
  );
}

/** Status is never colour alone: every badge carries an icon and a word. */
export function Badge({ status, children }: { status: Status; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${statusStyle[status]}`}>
      <StatusIcon status={status} />
      {children}
    </span>
  );
}

export function TagChip({ tag }: { tag: string }) {
  return <span className="rounded border border-line px-1.5 py-px font-mono text-xs text-ink-2">{tag}</span>;
}

export function Panel({ children, className = "", as: As = "section", label }: { children: ReactNode; className?: string; as?: "section" | "div"; label?: string }) {
  return (
    <As aria-label={label} className={`rounded-lg border border-line bg-panel ${className}`}>
      {children}
    </As>
  );
}

export function PanelHeader({ title, meta, id }: { title: string; meta?: ReactNode; id?: string }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-line px-4 py-3 sm:px-6">
      <h2 id={id} className="text-md font-semibold">
        {title}
      </h2>
      {meta && <div className="text-sm text-ink-3">{meta}</div>}
    </div>
  );
}

export function Kpi({ label, value, unit, sub, status }: { label: string; value: string; unit?: string; sub?: ReactNode; status?: Status }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-ink-3">{label}</dt>
      <dd className="mt-1 flex items-baseline gap-1">
        <span className={`num text-lg font-semibold ${status === "fail" ? "text-fail" : ""}`}>{value}</span>
        {unit && <span className="text-sm text-ink-3">{unit}</span>}
      </dd>
      {sub && <dd className="mt-0.5 text-xs text-ink-3">{sub}</dd>}
    </div>
  );
}

export function Crumbs({ items }: { items: { to?: string; label: string }[] }) {
  return (
    <nav aria-label="Breadcrumb" className="text-sm text-ink-3">
      <ol className="flex flex-wrap items-center gap-1.5">
        {items.map((it, i) => (
          <li key={i} className="flex items-center gap-1.5">
            {i > 0 && <span aria-hidden>/</span>}
            {it.to ? (
              <Link to={it.to} className="tap rounded hover:text-ink hover:underline underline-offset-4">
                {it.label}
              </Link>
            ) : (
              <span aria-current="page" className="text-ink-2">
                {it.label}
              </span>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}

export function Skeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div role="status" aria-live="polite" className="space-y-3 p-6">
      <span className="sr-only">Loading results</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-4 animate-pulse rounded bg-sunken" style={{ width: `${92 - ((i * 17) % 40)}%` }} />
      ))}
    </div>
  );
}

export function ErrorState({ message, what }: { message: string; what: string }) {
  const missing = message === "not-found";
  return (
    <Panel className="p-8">
      <div role="alert" className="max-w-prose">
        <Badge status={missing ? "neutral" : "fail"}>{missing ? "Not found" : "Could not load"}</Badge>
        <h2 className="mt-3 text-md font-semibold">{missing ? `This ${what} isn't in the report` : `The ${what} didn't load`}</h2>
        <p className="mt-1 text-ink-2">
          {missing
            ? "It may come from an older export. Go back to the overview to pick a run that exists."
            : `${message} Check the connection and reload the page.`}
        </p>
        <Link to="/demo" className="mt-4 inline-block font-medium text-accent-ink underline-offset-4 hover:underline">
          Back to overview
        </Link>
      </div>
    </Panel>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: ReactNode; action?: ReactNode }) {
  return (
    <div className="px-6 py-10 text-center">
      <p className="font-medium">{title}</p>
      <div className="mx-auto mt-1 max-w-md text-ink-3">{body}</div>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
