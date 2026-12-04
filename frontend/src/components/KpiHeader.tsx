"use client";

import type { ForensicFinding, SummaryKPIs } from "@/types/api";
import { formatINR, formatNumber } from "@/lib/format";
import { uniqueDocuments } from "@/lib/findings";
import { AnimatedNumber } from "@/components/AnimatedNumber";

interface KpiHeaderProps {
  kpis: SummaryKPIs;
  findings: ForensicFinding[];
  isDemo: boolean;
  animationKey?: string | number;
}

interface TileProps {
  label: string;
  value: React.ReactNode;
  detail: string;
  accent: string;
  valueClass?: string;
}

function Tile({ label, value, detail, accent, valueClass }: TileProps) {
  return (
    <article className="relative overflow-hidden rounded-lg border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
      <span className={`absolute inset-y-0 left-0 w-[3px] ${accent}`} aria-hidden="true" />
      <div className="pl-3">
        <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted">{label}</p>
        <p
          className={`mt-3 text-[28px] font-semibold leading-8 tracking-tight tabular-nums ${
            valueClass ?? "text-ink"
          }`}
        >
          {value}
        </p>
        <p className="mt-2 text-xs leading-5 text-muted">{detail}</p>
      </div>
    </article>
  );
}

export function KpiHeader({ kpis, findings, isDemo, animationKey }: KpiHeaderProps) {
  const flaggedDocuments = uniqueDocuments(findings).length;
  const ringCount = findings.filter((f) => f.category === "circular_trading").length;
  const critical = kpis.critical_findings;
  const high = kpis.high_findings;
  const ringTax = findings
    .filter((f) => f.category === "circular_trading")
    .reduce((sum, f) => sum + f.recoverable_amount_inr, 0);

  return (
    <section aria-label="Audit summary">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Tile
          label="Net recoverable"
          value={<AnimatedNumber value={kpis.total_recoverable_inr} isCurrency={true} animationKey={animationKey} />}
          detail={`Unique money across ${flaggedDocuments} flagged document${
            flaggedDocuments === 1 ? "" : "s"
          } — duplicate findings on the same invoice count once`}
          accent="bg-brand"
          valueClass="text-brand-strong"
        />
        {isDemo ? (
          <>
            <Tile
              label="Circular trading exposure"
              value={<AnimatedNumber value={kpis.circular_exposure_inr} isCurrency={true} animationKey={animationKey} />}
              detail={`Value circulating inside ${ringCount} detected ring${
                ringCount === 1 ? "" : "s"
              } — the tax at risk is ${formatINR(ringTax)}`}
              accent="bg-danger"
              valueClass="text-danger"
            />
            <Tile
              label="Blocked / at-risk ITC"
              value={<AnimatedNumber value={kpis.blocked_itc_inr} isCurrency={true} animationKey={animationKey} />}
              detail="Missing GSTR-2B entries and invoices from cancelled GSTINs"
              accent="bg-warning"
              valueClass="text-warning"
            />
          </>
        ) : (
          <>
            <Tile
              label="Circular trading exposure"
              value="Not run"
              detail="Ring detection needs the full transaction graph. Uploads are checked for HSN overcharge only."
              accent="bg-line-strong"
              valueClass="text-xl text-muted"
            />
            <Tile
              label="Blocked / at-risk ITC"
              value="Not run"
              detail="GSTR-2B reconciliation and cancelled-GSTIN checks are not run on uploaded invoices yet."
              accent="bg-line-strong"
              valueClass="text-xl text-muted"
            />
          </>
        )}
        <Tile
          label="Audit scope"
          value={<AnimatedNumber value={kpis.total_invoices} isCurrency={false} animationKey={animationKey} />}
          detail={`Invoices from ${formatNumber(kpis.total_vendors)} vendor${
            kpis.total_vendors === 1 ? "" : "s"
          } · ₹${formatNumber(Math.round(kpis.total_taxable_inr))} taxable value`}
          accent="bg-line-strong"
        />
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-danger-line bg-danger-soft px-2.5 py-1 font-medium text-danger">
          <span className="h-1.5 w-1.5 rounded-full bg-danger" aria-hidden="true" />
          {critical} critical
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-warning-line bg-warning-soft px-2.5 py-1 font-medium text-warning">
          <span className="h-1.5 w-1.5 rounded-full bg-warning" aria-hidden="true" />
          {high} high
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-2.5 py-1 font-medium text-ink-soft">
          {kpis.findings_count} finding{kpis.findings_count === 1 ? "" : "s"}
        </span>
        <span className="ml-auto hidden text-muted sm:inline">
          Every amount is computed from the source documents.
        </span>
      </div>
    </section>
  );
}
