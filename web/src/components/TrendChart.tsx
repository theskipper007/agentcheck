import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import type { HistoryPoint } from "../lib/types";
import { day, pct } from "../lib/format";
import { StatusIcon } from "./ui";

/** Pass rate per run, oldest to newest. One series, so no legend; points link to their run. */
export function TrendChart({ points, currentId }: { points: HistoryPoint[]; currentId: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const ref = useRef<HTMLElement>(null);
  const [W, setW] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  // Drawn at its real width so text stays at its real size on a phone.
  const H = W < 480 ? 200 : 220;
  const pad = { l: 40, r: 36, t: 16, b: 56 };
  const lo = 0.5;
  const hi = 1;
  const n = points.length;
  const x = (i: number) => pad.l + (n === 1 ? (W - pad.l - pad.r) / 2 : (i * (W - pad.l - pad.r)) / (n - 1));
  const y = (v: number) => pad.t + (1 - (Math.max(v, lo) - lo) / (hi - lo)) * (H - pad.t - pad.b);
  const ticks = [0.5, 0.75, 1];
  const path = points.map((p, i) => `${i ? "L" : "M"}${x(i)} ${y(p.stats.pass_rate)}`).join(" ");
  const hp = hover === null ? null : points[hover];

  return (
    <figure ref={ref} className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} className="block h-auto w-full" role="group" aria-label="Pass rate by run">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke="var(--line)" strokeWidth="1" />
            <text x={pad.l - 8} y={y(t) + 4} textAnchor="end" className="num fill-ink-3" fontSize="11">
              {Math.round(t * 100)}%
            </text>
          </g>
        ))}
        <path d={path} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        {points.map((p, i) => {
          const failed = !p.gate_passed;
          const current = p.id === currentId;
          return (
            <Link
              key={p.id}
              to={`/demo/runs/${p.id}`}
              aria-label={`${p.agent_version}: pass rate ${pct(p.stats.pass_rate)}, gate ${failed ? "failed" : "passed"}. Open run.`}
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
              onFocus={() => setHover(i)}
              onBlur={() => setHover(null)}
            >
              <rect x={x(i) - 28} y={pad.t} width={56} height={H - pad.t - pad.b + 44} fill="transparent" />
              <circle
                cx={x(i)}
                cy={y(p.stats.pass_rate)}
                r={current ? 6 : 5}
                fill={failed ? "var(--panel)" : "var(--accent)"}
                stroke={failed ? "var(--fail)" : "var(--panel)"}
                strokeWidth="2"
              />
              <text x={x(i)} y={H - pad.b + 20} textAnchor="middle" fontSize="12" className={`fill-ink ${current ? "font-semibold" : ""}`}>
                {p.agent_version}
              </text>
              <text x={x(i)} y={H - pad.b + 36} textAnchor="middle" fontSize="11" className={failed ? "fill-fail" : "fill-ink-3"}>
                {failed ? "gate failed" : "gate passed"}
              </text>
            </Link>
          );
        })}
      </svg>
      {hp && hover !== null && (
        <div
          role="tooltip"
          className="pointer-events-none absolute z-10 w-48 -translate-x-1/2 -translate-y-full rounded-md border border-line bg-panel p-3 text-sm shadow-sm"
          style={{ left: `${(x(hover) / W) * 100}%`, top: `${(y(hp.stats.pass_rate) / H) * 100}%`, marginTop: -12 }}
        >
          <div className="flex items-center justify-between font-medium">
            {hp.agent_version}
            <span className={`inline-flex items-center gap-1 text-xs ${hp.gate_passed ? "text-pass" : "text-fail"}`}>
              <StatusIcon status={hp.gate_passed ? "pass" : "fail"} />
              {hp.gate_passed ? "passed" : "failed"}
            </span>
          </div>
          <dl className="num mt-2 grid grid-cols-2 gap-y-0.5 text-ink-2">
            <dt>Pass rate</dt>
            <dd className="text-right text-ink">{pct(hp.stats.pass_rate)}</dd>
            <dt>pass^k</dt>
            <dd className="text-right text-ink">{pct(hp.stats.pass_k)}</dd>
            <dt>Violations</dt>
            <dd className="text-right text-ink">{hp.stats.violations}</dd>
          </dl>
          <div className="mt-2 text-xs text-ink-3">{day(hp.started_at)}</div>
        </div>
      )}
    </figure>
  );
}
