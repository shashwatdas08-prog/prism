"use client";

import type { FindingCategory, ForensicFinding, Severity } from "@/types/api";
import { formatINR2, formatINRCompact } from "@/lib/format";
import {
  CATEGORY_LABELS,
  CATEGORY_SHORT,
  SEVERITY_CHIP,
  SEVERITY_DOT,
  SEVERITY_LABELS,
  countByCategory,
  findingsPerDocument,
} from "@/lib/findings";

interface FindingsFeedProps {
  findings: ForensicFinding[];
  allFindings: ForensicFinding[];
  selectedFinding: ForensicFinding | null;
  category: FindingCategory | "all";
  severity: Severity | "all";
  onCategoryChange: (category: FindingCategory | "all") => void;
  onSeverityChange: (severity: Severity | "all") => void;
  onClearFilters: () => void;
  onSelect: (finding: ForensicFinding) => void;
}

const SEVERITIES: Severity[] = ["critical", "high", "medium", "low"];

export function FindingsFeed({
  findings,
  allFindings,
  selectedFinding,
  category,
  severity,
  onCategoryChange,
  onSeverityChange,
  onClearFilters,
  onSelect,
}: FindingsFeedProps) {
  const counts = countByCategory(allFindings);
  const perDocument = findingsPerDocument(allFindings);
  const selectedIsHidden =
    selectedFinding !== null &&
    !findings.some((finding) => finding.finding_id === selectedFinding.finding_id);
  const hasFilters = category !== "all" || severity !== "all";

  return (
    <section className="flex max-h-none flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-[0_1px_2px_rgba(15,23,42,0.04)] xl:max-h-[calc(100vh-88px)]">
      <div className="border-b border-line p-5">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-ink">Findings</h2>
          <span className="rounded-full border border-line bg-surface-muted px-2 py-0.5 text-[11px] tabular-nums text-muted">
            {findings.length} of {allFindings.length}
          </span>
        </div>
        <p className="mt-1 text-xs text-muted">
          Sorted by severity, then by money at risk.
        </p>

        <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Filter by risk type">
          <FilterChip
            active={category === "all"}
            onClick={() => onCategoryChange("all")}
            label="All"
            count={allFindings.length}
          />
          {(Object.keys(CATEGORY_LABELS) as FindingCategory[])
            .filter((key) => counts[key] > 0)
            .map((key) => (
              <FilterChip
                key={key}
                active={category === key}
                onClick={() => onCategoryChange(key)}
                label={CATEGORY_SHORT[key]}
                title={CATEGORY_LABELS[key]}
                count={counts[key]}
              />
            ))}
        </div>

        <div className="mt-2.5 flex items-center gap-2">
          <label htmlFor="severity-filter" className="text-[11px] font-medium text-muted">
            Severity
          </label>
          <select
            id="severity-filter"
            value={severity}
            onChange={(event) => onSeverityChange(event.target.value as Severity | "all")}
            className="rounded-md border border-line bg-surface px-2 py-1 text-xs text-ink-soft"
          >
            <option value="all">All severities</option>
            {SEVERITIES.map((value) => (
              <option key={value} value={value}>
                {SEVERITY_LABELS[value]}
              </option>
            ))}
          </select>
          {hasFilters && (
            <button
              type="button"
              onClick={onClearFilters}
              className="ml-auto text-[11px] font-medium text-brand hover:text-brand-strong"
            >
              Clear filters
            </button>
          )}
        </div>
      </div>

      <div className="min-h-0 flex-1 space-y-1.5 overflow-y-auto p-2">
        {selectedIsHidden && selectedFinding && (
          <div className="rounded-lg border border-warning-line bg-warning-soft p-3 text-xs text-warning">
            <p className="font-medium">The selected finding is hidden by this filter.</p>
            <button
              type="button"
              onClick={onClearFilters}
              className="mt-1 underline underline-offset-2"
            >
              Clear filters to show {selectedFinding.finding_id}
            </button>
          </div>
        )}

        {allFindings.length === 0 ? (
          <div className="px-4 py-14 text-center">
            <p className="text-sm font-medium text-ink">No findings in this audit</p>
            <p className="mt-1 text-xs leading-5 text-muted">
              The checks that ran did not flag any invoice. For uploads, only document extraction and
              HSN rate checks run, so this is not a full GST compliance clearance.
            </p>
          </div>
        ) : findings.length === 0 ? (
          <div className="px-4 py-14 text-center">
            <p className="text-sm font-medium text-ink">No findings match</p>
            <p className="mt-1 text-xs text-muted">
              Try a different risk type or severity.
            </p>
            {hasFilters && (
              <button
                type="button"
                onClick={onClearFilters}
                className="mt-3 rounded-md border border-line px-3 py-1.5 text-xs font-medium text-ink-soft hover:bg-surface-muted"
              >
                Clear filters
              </button>
            )}
          </div>
        ) : (
          findings.map((finding) => {
            const isSelected = selectedFinding?.finding_id === finding.finding_id;
            const sameDocument = perDocument.get(finding.evidence_doc_id) ?? 1;
            return (
              <button
                key={finding.finding_id}
                type="button"
                onClick={() => onSelect(finding)}
                aria-pressed={isSelected}
                className={`w-full rounded-lg border p-3 text-left transition ${
                  isSelected
                    ? "border-brand bg-brand-soft/60 ring-1 ring-brand"
                    : "border-line bg-surface hover:border-line-strong hover:bg-surface-muted"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${SEVERITY_CHIP[finding.severity]}`}
                      >
                        <span
                          className={`h-1 w-1 rounded-full ${SEVERITY_DOT[finding.severity]}`}
                          aria-hidden="true"
                        />
                        {SEVERITY_LABELS[finding.severity]}
                      </span>
                      <span className="text-[11px] font-medium text-ink-soft">
                        {CATEGORY_LABELS[finding.category]}
                      </span>
                    </div>

                    <p className="mt-1.5 line-clamp-2 text-xs leading-5 text-ink-soft">
                      {finding.explanation}
                    </p>

                    <div className="mt-2 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[10px] text-muted">
                      <span className="font-mono">{finding.evidence_doc_id}</span>
                      <span aria-hidden="true">·</span>
                      <span>{finding.finding_id}</span>
                      {sameDocument > 1 && (
                        <span className="rounded bg-warning-soft px-1.5 py-0.5 font-medium text-warning">
                          {sameDocument} findings on this invoice
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="shrink-0 text-right">
                    <div
                      className={`text-sm font-semibold tabular-nums ${
                        finding.recoverable_amount_inr > 0 ? "text-ink" : "text-warning"
                      }`}
                    >
                      {finding.recoverable_amount_inr > 0
                        ? formatINR2(finding.recoverable_amount_inr)
                        : "Compliance"}
                    </div>
                    {finding.billed_tax_inr > 0 && (
                      <div className="mt-0.5 text-[10px] tabular-nums text-muted">
                        billed {formatINRCompact(finding.billed_tax_inr)}
                      </div>
                    )}
                  </div>
                </div>
              </button>
            );
          })
        )}
      </div>
    </section>
  );
}

function FilterChip({
  active,
  onClick,
  label,
  title,
  count,
}: {
  active: boolean;
  onClick: () => void;
  label: string;
  title?: string;
  count: number;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      aria-pressed={active}
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
        active
          ? "border-brand bg-brand-soft text-brand-strong"
          : "border-line bg-surface text-muted hover:border-line-strong hover:text-ink"
      }`}
    >
      {label}
      <span className="tabular-nums opacity-60">{count}</span>
    </button>
  );
}
