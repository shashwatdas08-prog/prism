"use client";

import { SummaryKPIs, ForensicFinding } from "@/types/api";
import { formatINR } from "@/lib/format";

interface KpiHeaderProps {
  kpis: SummaryKPIs;
  findings: ForensicFinding[];
}

export function KpiHeader({ kpis, findings }: KpiHeaderProps) {
  const circularExposure = findings
    .filter(f => f.category === "circular_trading")
    .reduce((sum, f) => sum + f.recoverable_amount_inr, 0);

  const blockedITC = findings
    .filter(f => f.category === "blocked_itc_missing_gstr2b" || f.category === "cancelled_gstin")
    .reduce((sum, f) => sum + f.recoverable_amount_inr, 0);

  const tiles = [
    {
      label: "Total Recoverable Cash",
      value: formatINR(kpis.total_recoverable_inr),
      iconColor: "bg-emerald-500",
      icon: (
        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.105 0 2-.895 2-2s-.895-2-2-2-2 .895-2 2 .895 2 2 2zm0 12c-1.105 0-2-.895-2-2s.895-2 2-2 2 .895 2 2-.895 2-2 2z" />
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M0 0h24v24H0z" />
        </svg>
      ),
      valueColor: "text-emerald-700",
    },
    {
      label: "Circular Trading Exposure",
      value: formatINR(circularExposure),
      iconColor: "bg-crimson-500",
      icon: (
        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v3m0 0v3m0-3h3m-3 0H9m12 0a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
      ),
      valueColor: "text-crimson-700",
    },
    {
      label: "Blocked / At-Risk ITC",
      value: formatINR(blockedITC),
      iconColor: "bg-amber-500",
      icon: (
        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v3m0 0v3m0-3h3m-3 0H9m12 0a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
      ),
      valueColor: "text-amber-700",
    },
    {
      label: "Documents Audited",
      value: kpis.total_invoices.toLocaleString("en-IN"),
      iconColor: "bg-cobalt-500",
      icon: (
        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
      ),
      valueColor: "text-cobalt-700",
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
      {tiles.map((tile, i) => (
        <div key={i} className="rounded-2xl bg-white border border-card-border p-5 shadow-sm hover:shadow-md transition-shadow">
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span className={`w-8 h-8 rounded-lg ${tile.iconColor} flex items-center justify-center`}>
                  {tile.icon}
                </span>
              </div>
              <p className="text-sm font-medium text-slate-500">{tile.label}</p>
              <p className={`text-2xl sm:text-3xl font-bold tabular-nums mt-1 ${tile.valueColor}`}>
                {tile.value}
              </p>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}