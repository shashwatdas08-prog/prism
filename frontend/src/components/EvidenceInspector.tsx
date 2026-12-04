"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { ForensicFinding } from "@/types/api";
import { documentImageUrl, noticePdfUrl } from "@/lib/api";
import { formatINR2 } from "@/lib/format";
import { CATEGORY_LABELS, SEVERITY_CHIP, SEVERITY_LABELS, sortFindings } from "@/lib/findings";

interface EvidenceInspectorProps {
  finding: ForensicFinding | null;
  findings: ForensicFinding[];
  onClose: () => void;
  onSelect: (finding: ForensicFinding) => void;
}

type Tab = "scanned" | "extracted";

export function EvidenceInspector({
  finding,
  findings,
  onClose,
  onSelect,
}: EvidenceInspectorProps) {
  const [tab, setTab] = useState<Tab>("scanned");
  const [imageState, setImageState] = useState<"loading" | "ready" | "error">("loading");
  const [natural, setNatural] = useState({ width: 0, height: 0 });
  const imgRef = useRef<HTMLImageElement>(null);

  const ordered = useMemo(() => sortFindings(findings), [findings]);
  const index = finding ? ordered.findIndex((item) => item.finding_id === finding.finding_id) : -1;

  useEffect(() => {
    setTab("scanned");
    setImageState("loading");
    setNatural({ width: 0, height: 0 });
  }, [finding?.finding_id]);

  useEffect(() => {
    if (!finding) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [finding, onClose]);

  useEffect(() => {
    if (!finding) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [finding]);

  if (!finding) return null;

  const hasBbox = finding.evidence_bbox.length === 4 && natural.width > 0 && natural.height > 0;
  const bboxStyle = hasBbox
    ? {
        left: `${(finding.evidence_bbox[0] / natural.width) * 100}%`,
        top: `${(finding.evidence_bbox[1] / natural.height) * 100}%`,
        width: `${((finding.evidence_bbox[2] - finding.evidence_bbox[0]) / natural.width) * 100}%`,
        height: `${((finding.evidence_bbox[3] - finding.evidence_bbox[1]) / natural.height) * 100}%`,
        minHeight: 10,
        minWidth: 10,
      }
    : undefined;

  const go = (delta: number) => {
    if (ordered.length === 0 || index < 0) return;
    const next = ordered[(index + delta + ordered.length) % ordered.length];
    onSelect(next);
  };

  const gstr2bStatus =
    finding.category === "blocked_itc_missing_gstr2b"
      ? "Missing from GSTR-2B"
      : finding.category === "cancelled_gstin"
        ? "Vendor GSTIN cancelled"
        : "No mismatch recorded";

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        className="absolute inset-0 bg-ink/25 backdrop-blur-[1px]"
        onClick={onClose}
        aria-label="Close evidence panel"
      />

      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="evidence-title"
        className="animate-slide-in absolute inset-y-0 right-0 flex w-full max-w-xl flex-col border-l border-line bg-surface shadow-2xl"
      >
        <header className="flex items-start justify-between gap-3 border-b border-line p-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center rounded border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${SEVERITY_CHIP[finding.severity]}`}
              >
                {SEVERITY_LABELS[finding.severity]}
              </span>
              <span className="font-mono text-[11px] text-muted">{finding.finding_id}</span>
            </div>
            <h2 id="evidence-title" className="mt-1 text-base font-semibold text-ink">
              {CATEGORY_LABELS[finding.category]}
            </h2>
            <p className="mt-0.5 truncate font-mono text-xs text-muted">{finding.evidence_doc_id}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-line p-1.5 text-muted transition hover:bg-surface-muted hover:text-ink"
            aria-label="Close evidence panel"
          >
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </header>

        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
          <section className="rounded-xl border border-line p-3">
            <div className="flex items-center justify-between gap-3">
              <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted">
                X-Ray evidence
              </h3>
              <div className="inline-flex rounded-md border border-line bg-surface-muted p-0.5">
                <TabButton active={tab === "scanned"} onClick={() => setTab("scanned")}>
                  Scanned
                </TabButton>
                <TabButton active={tab === "extracted"} onClick={() => setTab("extracted")}>
                  Extracted
                </TabButton>
              </div>
            </div>

            {tab === "scanned" ? (
              <div className="mt-3">
                <div className="flex justify-center overflow-hidden rounded-lg border border-line bg-surface-muted p-2">
                  {imageState === "error" ? (
                    <div className="flex aspect-[3/4] max-h-[320px] flex-col items-center justify-center gap-2 p-6 text-center">
                      <span className="grid h-10 w-10 place-items-center rounded-full border border-line bg-surface text-muted">
                        <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M4 16l4.5-4.5 3 3L16 10l4 4M5 20h14a1 1 0 001-1V5a1 1 0 00-1-1H5a1 1 0 00-1 1v14a1 1 0 001 1z" />
                        </svg>
                      </span>
                      <p className="text-sm font-medium text-ink">Preview not available</p>
                      <p className="max-w-xs text-xs text-muted">
                        The document image for <span className="font-mono">{finding.evidence_doc_id}</span>{" "}
                        could not be loaded. The extracted values are still complete in the other tab.
                      </p>
                    </div>
                  ) : (
                    <div className="relative inline-block">
                      {imageState === "loading" && (
                        <div className="aspect-[3/4] max-h-[320px] w-[240px] animate-pulse bg-line/40" />
                      )}
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        ref={imgRef}
                        src={documentImageUrl(finding.evidence_doc_id)}
                        alt={`Scanned invoice ${finding.evidence_doc_id}`}
                        className={`max-h-[320px] w-auto object-contain ${
                          imageState === "loading" ? "hidden" : "block"
                        }`}
                        onLoad={(event) => {
                          const image = event.currentTarget;
                          setNatural({
                            width: image.naturalWidth,
                            height: image.naturalHeight,
                          });
                          setImageState("ready");
                        }}
                        onError={() => setImageState("error")}
                      />
                      {hasBbox && bboxStyle && (
                        <div
                          className="pointer-events-none absolute rounded-[2px] border-2 border-danger bg-danger/10"
                          style={bboxStyle}
                        >
                          <span className="absolute -top-5 left-0 rounded bg-danger px-1 py-0.5 text-[9px] font-semibold uppercase tracking-wide text-white">
                            Finding
                          </span>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {imageState === "ready" && !hasBbox && (
                  <p className="mt-2 rounded-md border border-warning-line bg-warning-soft px-2.5 py-1.5 text-[11px] text-warning">
                    Highlight unavailable for this finding. The document is shown without a
                    bounding box.
                  </p>
                )}
                {hasBbox && (
                  <p className="mt-2 text-[11px] text-muted">
                    Red box = the region the engine used as evidence.
                  </p>
                )}
              </div>
            ) : (
              <dl className="mt-3 divide-y divide-line text-xs">
                <InfoRow label="Document" value={finding.evidence_doc_id} mono />
                <InfoRow label="Risk type" value={CATEGORY_LABELS[finding.category]} />
                <InfoRow label="Severity" value={SEVERITY_LABELS[finding.severity]} />
                <InfoRow label="Billed tax" value={formatINR2(finding.billed_tax_inr)} mono />
                <InfoRow label="Legal tax" value={formatINR2(finding.legal_tax_inr)} mono />
                <InfoRow
                  label="Recoverable"
                  value={
                    finding.recoverable_amount_inr > 0
                      ? formatINR2(finding.recoverable_amount_inr)
                      : "Compliance issue — no rupee recovery"
                  }
                  mono
                  strong
                />
                <InfoRow label="GSTIN / GSTR-2B" value={gstr2bStatus} />
                <InfoRow label="Statutory basis" value={finding.statutory_reference} />
              </dl>
            )}
          </section>

          <section className="rounded-xl border border-line p-3">
            <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted">
              Money trail
            </h3>
            <div className="mt-2 grid grid-cols-3 gap-2">
              <MoneyCell label="Billed tax" value={finding.billed_tax_inr} />
              <MoneyCell label="Legal tax" value={finding.legal_tax_inr} />
              <MoneyCell label="Recoverable" value={finding.recoverable_amount_inr} emphasis />
            </div>
            {finding.exposure_inr > 0 && finding.exposure_inr !== finding.recoverable_amount_inr && (
              <p className="mt-2 border-t border-line pt-2 text-[11px] text-muted">
                Value exposed by this pattern:{" "}
                <span className="font-semibold tabular-nums text-ink">
                  {formatINR2(finding.exposure_inr)}
                </span>
              </p>
            )}
          </section>

          <section className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted">
              Why this was flagged
            </h3>
            <p className="text-sm leading-6 text-ink-soft">{finding.explanation}</p>
          </section>

          <section className="rounded-lg border border-brand-line bg-brand-soft p-3">
            <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-brand-strong">
              Recommended action
            </h3>
            <p className="mt-1 text-xs leading-5 text-brand-strong">{finding.recommended_action}</p>
          </section>

          <a
            href={noticePdfUrl(finding.finding_id)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-strong"
          >
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 3v12m0 0l4-4m-4 4l-4-4M5 21h14" />
            </svg>
            Download legal debit note (PDF)
          </a>
          <p className="text-center text-[11px] text-muted">
            Generated from this finding. Verify with your tax consultant before filing.
          </p>
        </div>

        <footer className="flex items-center justify-between gap-3 border-t border-line p-3">
          <button
            type="button"
            onClick={() => go(-1)}
            className="rounded-md border border-line px-3 py-1.5 text-xs font-medium text-ink-soft hover:bg-surface-muted"
          >
            ← Previous
          </button>
          <span className="text-xs tabular-nums text-muted">
            {index >= 0 ? index + 1 : 0} of {ordered.length}
          </span>
          <button
            type="button"
            onClick={() => go(1)}
            className="rounded-md border border-line px-3 py-1.5 text-xs font-medium text-ink-soft hover:bg-surface-muted"
          >
            Next →
          </button>
        </footer>
      </aside>
    </div>
  );
}

function TabButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`rounded px-2 py-1 text-[11px] font-medium transition ${
        active ? "bg-surface text-ink shadow-sm" : "text-muted hover:text-ink"
      }`}
    >
      {children}
    </button>
  );
}

function InfoRow({
  label,
  value,
  mono,
  strong,
}: {
  label: string;
  value: string;
  mono?: boolean;
  strong?: boolean;
}) {
  return (
    <div className="grid grid-cols-[116px_1fr] gap-3 py-2">
      <dt className="text-muted">{label}</dt>
      <dd
        className={`${mono ? "tabular-nums" : ""} ${
          strong ? "font-semibold text-ink" : "text-ink-soft"
        } ${label === "Document" ? "font-mono text-[11px]" : ""}`}
      >
        {value}
      </dd>
    </div>
  );
}

function MoneyCell({
  label,
  value,
  emphasis,
}: {
  label: string;
  value: number;
  emphasis?: boolean;
}) {
  return (
    <div className={`rounded-lg border p-2 ${emphasis ? "border-brand-line bg-brand-soft" : "border-line bg-surface-muted"}`}>
      <div className="text-[10px] font-medium uppercase tracking-wide text-muted">{label}</div>
      <div
        className={`mt-0.5 text-sm font-semibold tabular-nums ${
          emphasis ? "text-brand-strong" : "text-ink"
        }`}
      >
        {value > 0 ? formatINR2(value) : "—"}
      </div>
    </div>
  );
}
