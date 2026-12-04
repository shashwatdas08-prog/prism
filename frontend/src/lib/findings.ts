import type { FindingCategory, ForensicFinding, Severity } from "@/types/api";

export const CATEGORY_LABELS: Record<FindingCategory, string> = {
  circular_trading: "Circular trading",
  hsn_overcharge: "HSN overcharge",
  blocked_itc_missing_gstr2b: "Missing GSTR-2B / blocked ITC",
  cancelled_gstin: "Cancelled GSTIN",
  split_invoice_evasion: "Split invoice evasion",
  fuzzy_duplicate: "Duplicate invoice",
};

export const CATEGORY_SHORT: Record<FindingCategory, string> = {
  circular_trading: "Circular",
  hsn_overcharge: "HSN",
  blocked_itc_missing_gstr2b: "ITC / 2B",
  cancelled_gstin: "Cancelled",
  split_invoice_evasion: "Split",
  fuzzy_duplicate: "Duplicate",
};

export const SEVERITY_ORDER: Record<Severity, number> = {
  critical: 0,
  high: 1,
  medium: 2,
  low: 3,
};

export const SEVERITY_LABELS: Record<Severity, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};

export const SEVERITY_CHIP: Record<Severity, string> = {
  critical: "bg-danger-soft text-danger border-danger-line",
  high: "bg-warning-soft text-warning border-warning-line",
  medium: "bg-brand-soft text-brand-strong border-brand-line",
  low: "bg-surface-muted text-muted border-line",
};

export const SEVERITY_DOT: Record<Severity, string> = {
  critical: "bg-danger",
  high: "bg-warning",
  medium: "bg-brand",
  low: "bg-muted",
};

export const CATEGORY_BAR: Record<FindingCategory, string> = {
  circular_trading: "bg-danger",
  hsn_overcharge: "bg-warning",
  blocked_itc_missing_gstr2b: "bg-brand",
  cancelled_gstin: "bg-danger",
  split_invoice_evasion: "bg-muted",
  fuzzy_duplicate: "bg-warning",
};

export function sortFindings(findings: ForensicFinding[]): ForensicFinding[] {
  return [...findings].sort((a, b) => {
    const severity = SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity];
    if (severity !== 0) return severity;
    return b.recoverable_amount_inr - a.recoverable_amount_inr;
  });
}

export function countByCategory(findings: ForensicFinding[]): Record<FindingCategory, number> {
  const counts = Object.fromEntries(
    Object.keys(CATEGORY_LABELS).map((key) => [key, 0]),
  ) as Record<FindingCategory, number>;
  for (const finding of findings) counts[finding.category] += 1;
  return counts;
}

export function uniqueDocuments(findings: ForensicFinding[]): string[] {
  return [...new Set(findings.map((finding) => finding.evidence_doc_id))];
}

export function findingsPerDocument(findings: ForensicFinding[]): Map<string, number> {
  const map = new Map<string, number>();
  for (const finding of findings) {
    map.set(finding.evidence_doc_id, (map.get(finding.evidence_doc_id) ?? 0) + 1);
  }
  return map;
}

export function moneyByCategory(
  findings: ForensicFinding[],
): { category: FindingCategory; amount: number }[] {
  const totals = new Map<FindingCategory, number>();
  for (const finding of findings) {
    totals.set(
      finding.category,
      (totals.get(finding.category) ?? 0) + finding.recoverable_amount_inr,
    );
  }
  return [...totals.entries()]
    .map(([category, amount]) => ({ category, amount }))
    .sort((a, b) => b.amount - a.amount);
}
