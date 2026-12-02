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
    { label: "Total Recoverable Cash", value: formatINR(kpis.total_recoverable_inr), color: "from-emerald-500 to-emerald-700" },
    { label: "Circular Trading Exposure", value: formatINR(circularExposure), color: "from-rose-500 to-rose-700" },
    { label: "Blocked / At-Risk ITC", value: formatINR(blockedITC), color: "from-amber-500 to-amber-700" },
    { label: "Documents Audited", value: kpis.total_invoices.toLocaleString("en-IN"), color: "from-sky-500 to-sky-700" },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
      {tiles.map((tile, i) => (
        <div key={i} className="rounded-xl bg-gradient-to-br bg-slate-900/60 p-5 border border-slate-700/50 shadow-lg">
          <div className="text-slate-400 text-sm font-medium mb-1">{tile.label}</div>
          <div className={`text-2xl sm:text-3xl font-bold text-transparent bg-clip-text bg-gradient-to-r ${tile.color}`}>
            {tile.value}
          </div>
        </div>
      ))}
    </div>
  );
}