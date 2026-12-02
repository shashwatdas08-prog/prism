"use client";

import { ForensicFinding } from "@/types/api";
import { formatINR } from "@/lib/format";

interface FindingsFeedProps {
  findings: ForensicFinding[];
  onSelect: (finding: ForensicFinding) => void;
}

const severityColor: Record<string, string> = {
  critical: "bg-rose-500/20 text-rose-400 border-rose-500/30",
  high: "bg-amber-500/20 text-amber-400 border-amber-500/30",
  medium: "bg-sky-500/20 text-sky-400 border-sky-500/30",
  low: "bg-slate-500/20 text-slate-400 border-slate-500/30",
};

const categoryLabel: Record<string, string> = {
  circular_trading: "Circular Trading",
  hsn_overcharge: "HSN Overcharge",
  blocked_itc_missing_gstr2b: "Blocked ITC / Missing GSTR-2B",
  cancelled_gstin: "Cancelled GSTIN",
  split_invoice_evasion: "Split Invoice Evasion",
  fuzzy_duplicate: "Fuzzy Duplicate",
};

export function FindingsFeed({ findings, onSelect }: FindingsFeedProps) {
  return (
    <div className="space-y-3">
      <h3 className="text-lg font-semibold text-slate-100 mb-2">Forensic Findings ({findings.length})</h3>
      <div className="space-y-2 max-h-[500px] overflow-y-auto">
        {findings
          .sort((a, b) => b.recoverable_amount_inr - a.recoverable_amount_inr)
          .map(finding => (
            <button
              key={finding.finding_id}
              onClick={() => onSelect(finding)}
              className={`w-full text-left rounded-lg border p-4 transition ${severityColor[finding.severity]} hover:border-opacity-50 hover:bg-opacity-30`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-mono text-slate-400">{finding.finding_id}</span>
                    <span className="text-xs uppercase tracking-wider">{categoryLabel[finding.category] || finding.category}</span>
                  </div>
                  <p className="text-sm text-slate-300 line-clamp-2">{finding.explanation}</p>
                  <div className="flex items-center gap-2 mt-2 text-xs text-slate-500">
                    <span>📄 {finding.evidence_doc_id}</span>
                    <span>🏷️ {finding.severity.toUpperCase()}</span>
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-lg font-bold">{finding.recoverable_amount_inr > 0 ? formatINR(finding.recoverable_amount_inr) : "Compliance"}</div>
                  <div className="text-xs text-slate-500">{finding.severity.toUpperCase()}</div>
                </div>
              </div>
            </button>
          ))}
        {findings.length === 0 && (
          <div className="text-center py-12 text-slate-500">No findings — clean audit</div>
        )}
      </div>
    </div>
  );
}