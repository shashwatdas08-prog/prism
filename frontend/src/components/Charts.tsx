"use client";

import type { ForensicFinding, SummaryKPIs } from "@/types/api";
import { formatINR, formatNumber } from "@/lib/format";
import {
  CATEGORY_BAR,
  CATEGORY_LABELS,
  moneyByCategory,
  uniqueDocuments,
} from "@/lib/findings";

interface ChartProps {
  findings: ForensicFinding[];
}

export function RecoveryChart({ findings }: ChartProps) {
  const rows = moneyByCategory(findings).filter((row) => row.amount > 0);
  const max = Math.max(...rows.map((row) => row.amount), 1);
  const complianceOnly = findings.filter((finding) => finding.recoverable_amount_inr === 0).length;

  return (
    <section className="rounded-lg border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-ink">Recovery by risk type</h2>
          <p className="mt-0.5 text-xs text-muted">
            Category totals can exceed net recoverable when one invoice raises two findings.
          </p>
        </div>
      </div>

      {rows.length === 0 ? (
        <div className="mt-6 rounded-lg border border-dashed border-line py-12 text-center text-sm text-muted">
          No monetary recoveries in this audit.
        </div>
      ) : (
        <ul className="mt-4 space-y-3">
          {rows.map((row) => (
            <li key={row.category}>
              <div className="flex items-baseline justify-between gap-3">
                <span className="text-xs font-medium text-ink-soft">
                  {CATEGORY_LABELS[row.category]}
                </span>
                <span className="text-xs font-semibold tabular-nums text-ink">
                  {formatINR(row.amount)}
                </span>
              </div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-surface-muted">
                <div
                  className={`h-2 rounded-full ${CATEGORY_BAR[row.category]}`}
                  style={{ width: `${Math.max(2, (row.amount / max) * 100)}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}

      {complianceOnly > 0 && (
        <p className="mt-4 border-t border-line pt-3 text-[11px] text-muted">
          {complianceOnly} compliance finding{complianceOnly === 1 ? "" : "s"}{" "}
          {complianceOnly === 1 ? "carries" : "carry"} no rupee recovery and{" "}
          {complianceOnly === 1 ? "is" : "are"} shown in the feed.
        </p>
      )}
    </section>
  );
}

interface CoverageChartProps extends ChartProps {
  kpis: SummaryKPIs;
}

export function CoverageChart({ findings, kpis }: CoverageChartProps) {
  const flagged = uniqueDocuments(findings).length;
  const total = Math.max(kpis.total_invoices, flagged, 1);
  const clean = Math.max(total - flagged, 0);
  const percentage = Math.round((flagged / total) * 100);

  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const flaggedLength = (flagged / total) * circumference;

  return (
    <section className="rounded-lg border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
      <h2 className="text-sm font-semibold text-ink">Audit coverage</h2>
      <p className="mt-0.5 text-xs text-muted">
        Documents with at least one finding, out of everything audited.
      </p>

      <div className="mt-4 flex items-center gap-5">
        <svg
          viewBox="0 0 140 140"
          className="h-[132px] w-[132px] shrink-0"
          role="img"
          aria-label={`${flagged} of ${total} documents flagged`}
        >
          <circle cx="70" cy="70" r={radius} fill="none" stroke="#e2e8f0" strokeWidth="14" />
          <circle
            cx="70"
            cy="70"
            r={radius}
            fill="none"
            stroke="#b42318"
            strokeWidth="14"
            strokeLinecap="round"
            strokeDasharray={`${flaggedLength} ${circumference - flaggedLength}`}
            transform="rotate(-90 70 70)"
          />
          <text
            x="70"
            y="66"
            textAnchor="middle"
            className="fill-ink text-[22px] font-semibold"
            style={{ fontVariantNumeric: "tabular-nums" }}
          >
            {percentage}%
          </text>
          <text x="70" y="84" textAnchor="middle" className="fill-muted text-[10px]">
            flagged
          </text>
        </svg>

        <dl className="min-w-0 flex-1 space-y-2 text-xs">
          <div className="flex items-center justify-between gap-3">
            <dt className="flex items-center gap-2 text-muted">
              <span className="h-2 w-2 rounded-full bg-danger" aria-hidden="true" />
              Flagged documents
            </dt>
            <dd className="font-semibold tabular-nums text-ink">{formatNumber(flagged)}</dd>
          </div>
          <div className="flex items-center justify-between gap-3">
            <dt className="flex items-center gap-2 text-muted">
              <span className="h-2 w-2 rounded-full bg-line-strong" aria-hidden="true" />
              Clean documents
            </dt>
            <dd className="font-semibold tabular-nums text-ink">{formatNumber(clean)}</dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-t border-line pt-2">
            <dt className="text-muted">Total audited</dt>
            <dd className="font-semibold tabular-nums text-ink">{formatNumber(total)}</dd>
          </div>
          <div className="flex items-center justify-between gap-3">
            <dt className="text-muted">Findings raised</dt>
            <dd className="font-semibold tabular-nums text-ink">
              {formatNumber(kpis.findings_count)}
            </dd>
          </div>
        </dl>
      </div>
    </section>
  );
}
