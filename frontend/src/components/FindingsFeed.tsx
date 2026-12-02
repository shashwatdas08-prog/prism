"use client";

import { ForensicFinding } from "@/types/api";
import { formatINR } from "@/lib/format";

interface FindingsFeedProps {
  findings: ForensicFinding[];
  onSelect: (finding: ForensicFinding) => void;
}

const severityColor: Record<string, string> = {
  critical: "bg-crimson-50 text-crimson-700 border-crimson-200",
  high: "bg-amber-50 text-amber-700 border-amber-200",
  medium: "bg-sky-50 text-sky-700 border-sky-200",
  low: "bg-slate-50 text-slate-600 border-slate-200",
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
      <h3 className="text-lg font-semibold text-slate-900 mb-2">Forensic Findings ({findings.length})</h3>
      <div className="space-y-2 max-h-[500px] overflow-y-auto">
        {findings
          .sort((a, b) => b.recoverable_amount_inr - a.recoverable_amount_inr)
          .map(finding => (
            <button
              key={finding.finding_id}
              onClick={() => onSelect(finding)}
              className={`w-full text-left rounded-xl border p-4 transition ${severityColor[finding.severity]} hover:border-opacity-50 hover:bg-opacity-30`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-mono text-slate-400">{finding.finding_id}</span>
                    <span className="text-xs font-medium text-slate-700 uppercase tracking-wider">{categoryLabel[finding.category] || finding.category}</span>
                  </div>
                  <p className="text-sm text-slate-600 line-clamp-2">{finding.explanation}</p>
                  <div className="flex items-center gap-2 mt-2 text-xs text-slate-500">
                    <span>📄 {finding.evidence_doc_id}</span>
                    <span className="text-xs font-medium uppercase">{finding.severity}</span>
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-lg font-bold tabular-nums text-slate-900">{finding.recoverable_amount_inr > 0 ? `₹${finding.recoverable_amount_inr.toLocaleString("en-IN")}` : "Compliance"}</div>
                  <div className="text-xs text-slate-500 capitalize">{finding.severity}</div>
                </div>
              </div>
            </button>
          ))}
        {findings.length === 0 && (
          <div className="text-center py-12 text-slate-400">
            <svg className="w-12 h-12 mx-auto text-slate-300 mb-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            <p className="text-slate-500">No findings — clean audit</p>
          </div>
        )}
      </div>
    </div>
  );
}