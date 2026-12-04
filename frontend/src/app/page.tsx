"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useAudit } from "@/hooks/useAudit";
import { Header } from "@/components/Header";
import { KpiHeader } from "@/components/KpiHeader";
import { ForensicGraph } from "@/components/ForensicGraph";
import { FindingsFeed } from "@/components/FindingsFeed";
import { EvidenceInspector } from "@/components/EvidenceInspector";
import { UploadDrawer } from "@/components/UploadDrawer";
import { CoverageChart, RecoveryChart } from "@/components/Charts";
import { apiUrl } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { sortFindings } from "@/lib/findings";
import type {
  FindingCategory,
  ForensicFinding,
  GraphPayload,
  Severity,
} from "@/types/api";

const MAX_WIDTH = "mx-auto w-full max-w-[1440px] px-4 lg:px-8";

export default function Home() {
  const { payload, loading, error, loadSample, applyPayload } = useAudit();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [showWelcomeOverlay, setShowWelcomeOverlay] = useState(true);
  const [category, setCategory] = useState<FindingCategory | "all">("all");
  const [severity, setSeverity] = useState<Severity | "all">("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [toast, setToast] = useState<string | null>(null);
  const [animationKey, setAnimationKey] = useState<number>(0);

  // Removed automatic loadSample() on mount so app opens on initial landing/empty view
  // until user triggers an audit ("Run demo" / "Run sample" or uploading invoices).

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    if (!selectedId || !payload) return;
    if (!payload.findings.some((finding) => finding.finding_id === selectedId)) {
      setSelectedId(null);
    }
  }, [payload, selectedId]);

  const selectedFinding = useMemo(
    () => payload?.findings.find((finding) => finding.finding_id === selectedId) ?? null,
    [payload, selectedId],
  );

  const filteredFindings = useMemo(() => {
    if (!payload) return [];
    let list = payload.findings;
    
    // Category & Severity filters
    if (category !== "all") list = list.filter((finding) => finding.category === category);
    if (severity !== "all") list = list.filter((finding) => finding.severity === severity);

    // GSTIN / text search filter
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase().trim();
      list = list.filter((f) => {
        const findingId = f.finding_id.toLowerCase();
        const cat = f.category.toLowerCase();
        const explanation = f.explanation.toLowerCase();
        const action = f.recommended_action.toLowerCase();
        const docId = f.evidence_doc_id.toLowerCase();
        const stat = f.statutory_reference.toLowerCase();

        // Also check if any involved node matches GSTIN or name
        const involvedNodes = f.involved_node_ids
          .map((id) => payload.nodes.find((n) => n.node_id === id))
          .filter(Boolean);

        const nodeMatch = involvedNodes.some(
          (n) =>
            (n?.gstin && n.gstin.toLowerCase().includes(q)) ||
            (n?.name && n.name.toLowerCase().includes(q)) ||
            n?.node_id.toLowerCase().includes(q),
        );

        return (
          findingId.includes(q) ||
          cat.includes(q) ||
          explanation.includes(q) ||
          action.includes(q) ||
          docId.includes(q) ||
          stat.includes(q) ||
          nodeMatch
        );
      });
    }

    return sortFindings(list);
  }, [payload, category, severity, searchQuery]);

  const runSample = useCallback(async () => {
    setSelectedId(null);
    setCategory("all");
    setSeverity("all");
    setSearchQuery("");
    setToast(null);
    await loadSample();
    setAnimationKey((prev) => prev + 1);
  }, [loadSample]);

  const isEmptyWorkspace = useMemo(() => {
    if (!payload) return true;
    return payload.nodes.length === 0 && payload.summary_kpis.total_invoices === 0 && payload.findings.length === 0;
  }, [payload]);

  const handleUploaded = useCallback(
    (data: GraphPayload) => {
      applyPayload(data);
      setSelectedId(null);
      setCategory("all");
      setSeverity("all");
      setSearchQuery("");
      setAnimationKey((prev) => prev + 1);
      setToast(
        `Uploaded audit loaded — ${formatNumber(data.summary_kpis.total_invoices)} invoice${
          data.summary_kpis.total_invoices === 1 ? "" : "s"
        } analysed.`,
      );
      window.scrollTo({ top: 0, behavior: "smooth" });
    },
    [applyPayload],
  );

  const handleSelect = useCallback((finding: ForensicFinding) => {
    setSelectedId(finding.finding_id);
  }, []);

  const clearFilters = useCallback(() => {
    setCategory("all");
    setSeverity("all");
    setSearchQuery("");
  }, []);

  const handleScrollTop = useCallback(() => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  return (
    <div className="min-h-screen bg-canvas relative">
      {/* Onboarding Overlay */}
      {showWelcomeOverlay && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 sm:p-6 backdrop-blur-sm">
          <div className="w-full max-w-[520px] rounded-xl border border-line bg-surface p-6 shadow-xl sm:p-8">
            <div className="flex items-start gap-3">
              <span className="grid h-11 w-11 shrink-0 place-items-center rounded-lg bg-brand text-white">
                <svg className="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 3l9 17H3L12 3z" />
                  <path strokeLinecap="round" d="M12 3v17M8.2 16.2h7.6" />
                </svg>
              </span>
              <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">PRISM</p>
                <h1 className="mt-1 text-[22px] font-semibold leading-8 tracking-tight text-ink">
                  Forensic GST &amp; ITC Intelligence
                </h1>
              </div>
            </div>
            <p className="mt-4 max-w-[44ch] text-sm leading-6 text-ink-soft">
              Detect circular trading, mismatched ITC claims, blocked credits, and vendor tax discrepancies across your invoices with a deterministic audit trail.
            </p>
            <div className="mt-6 flex flex-col gap-3 sm:flex-row">
              <button
                type="button"
                onClick={() => {
                  setShowWelcomeOverlay(false);
                  loadSample();
                }}
                className="inline-flex h-10 items-center justify-center rounded-md bg-brand px-4 text-[13px] font-semibold text-white transition hover:bg-brand-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                Run demo case (48 invoices)
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowWelcomeOverlay(false);
                  setUploadOpen(true);
                }}
                className="inline-flex h-10 items-center justify-center rounded-md border border-line-strong bg-surface px-4 text-[13px] font-medium text-ink transition hover:bg-surface-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                Upload your own bills
              </button>
            </div>
          </div>
        </div>
      )}

      <Header
        payload={payload}
        loading={loading}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        onRunSample={runSample}
        isEmptyWorkspace={isEmptyWorkspace}
        onOpenUpload={() => setUploadOpen(true)}
        onScrollTop={handleScrollTop}
      />

      {payload && (
        <div
          className={`border-b ${
            isEmptyWorkspace
              ? "border-line bg-surface-muted"
              : payload.is_demo
                ? "border-brand-line bg-brand-soft/60"
                : "border-warning-line bg-warning-soft/60"
          }`}
        >
          <div className={`${MAX_WIDTH} flex flex-wrap items-center gap-x-2 gap-y-2 py-2.5 text-xs leading-5`}>
            <span
              className={`font-medium ${
                isEmptyWorkspace ? "text-ink" : payload.is_demo ? "text-brand-strong" : "text-warning"
              }`}
            >
              {isEmptyWorkspace ? "Empty workspace" : payload.dataset_label}
            </span>
            <span className={isEmptyWorkspace ? "text-muted" : payload.is_demo ? "text-brand-strong/90" : "text-warning/90"}>
              {isEmptyWorkspace
                ? "No audit loaded. Run the sample dataset or upload invoices to begin."
                : payload.is_demo
                  ? "Synthetic Q3 FY25–26 invoices. Figures are computed from bundled source documents."
                  : "Uploaded run: document extraction and statutory HSN checks only. GSTR-2B reconciliation, bank matching, and ring detection are not performed yet. Verify extracted amounts against source files."}
            </span>
            {isEmptyWorkspace && (
              <button
                type="button"
                onClick={runSample}
                className="ml-auto text-xs font-medium text-brand underline-offset-2 hover:text-brand-strong hover:underline"
              >
                Run sample →
              </button>
            )}
            {!isEmptyWorkspace && !payload.is_demo && (
              <button
                type="button"
                onClick={runSample}
                className="ml-auto text-xs font-medium text-warning underline-offset-2 hover:underline"
              >
                Back to demo →
              </button>
            )}
          </div>
        </div>
      )}

      {!payload && loading && <DashboardSkeleton />}

      {!payload && !loading && error && (
        <main className="flex min-h-[70vh] items-center justify-center px-4">
          <div className="w-full max-w-md rounded-xl border border-line bg-surface p-6 text-center shadow-sm">
            <span className="mx-auto grid h-11 w-11 place-items-center rounded-full border border-danger-line bg-danger-soft text-danger">
              <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v4m0 4h.01M10.3 4.6L2.7 18a1.5 1.5 0 001.3 2.2h16a1.5 1.5 0 001.3-2.2L13.7 4.6a1.5 1.5 0 00-2.6 0z" />
              </svg>
            </span>
            <h1 className="mt-3 text-lg font-semibold text-ink">Backend unreachable</h1>
            <p className="mt-1 text-sm leading-6 text-muted">
              Start the FastAPI server, then retry. The dashboard needs it to run the forensic
              engine and serve invoice images.
            </p>
            <code className="mt-3 block rounded-md border border-line bg-surface-muted px-2 py-1.5 text-[11px] text-ink-soft">
              {apiUrl("")}
            </code>
            <button
              type="button"
              onClick={runSample}
              className="mt-4 rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white hover:bg-brand-strong"
            >
              Retry
            </button>
          </div>
        </main>
      )}

      {!payload && !loading && !error && (
        <main className="flex min-h-[70vh] items-center justify-center px-4">
          <div className="w-full max-w-md rounded-xl border border-line bg-surface p-6 text-center shadow-sm">
            <h1 className="text-lg font-semibold text-ink">No audit loaded</h1>
            <p className="mt-1 text-sm leading-6 text-muted">
              Run the bundled sample to see the full forensic graph, or upload your own invoices.
            </p>
            <div className="mt-4 flex justify-center gap-2">
              <button
                type="button"
                onClick={runSample}
                className="rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white hover:bg-brand-strong"
              >
                Run sample audit
              </button>
              <button
                type="button"
                onClick={() => setUploadOpen(true)}
                className="rounded-lg border border-line px-4 py-2 text-sm font-semibold text-ink-soft hover:bg-surface-muted"
              >
                Upload invoices
              </button>
            </div>
          </div>
        </main>
      )}

      {payload && (
        <main className={`${MAX_WIDTH} space-y-4 py-5`}>
          {error && (
            <div
              role="alert"
              className="flex flex-wrap items-center gap-2 rounded-lg border border-danger-line bg-danger-soft px-3 py-2 text-xs text-danger"
            >
              <span className="font-semibold">Refresh failed:</span>
              <span>{error}</span>
              <button
                type="button"
                onClick={runSample}
                className="ml-auto font-semibold underline underline-offset-2"
              >
                Retry
              </button>
            </div>
          )}

          {searchQuery && (
            <div className="flex items-center justify-between rounded-lg border border-brand-line bg-brand-soft px-3 py-2 text-xs text-brand-strong">
              <span>
                Filtering findings by query: <strong className="font-semibold">&ldquo;{searchQuery}&rdquo;</strong> ({filteredFindings.length} result{filteredFindings.length === 1 ? "" : "s"} found)
              </span>
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                className="font-semibold underline underline-offset-2 hover:text-ink"
              >
                Clear search
              </button>
            </div>
          )}

          <KpiHeader
            kpis={payload.summary_kpis}
            findings={payload.findings}
            isDemo={payload.is_demo}
          />

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
            <div className="space-y-4 xl:col-span-2">
              <ForensicGraph
                payload={payload}
                selectedFinding={selectedFinding}
                onSelectFinding={handleSelect}
                onRunSample={() => {}}
                onOpenUpload={() => {}}
              />
              <div className="grid gap-4 md:grid-cols-2">
                <RecoveryChart findings={payload.findings} />
                <CoverageChart findings={payload.findings} kpis={payload.summary_kpis} />
              </div>
            </div>

            <div className="xl:col-span-1">
              <div className="xl:sticky xl:top-[76px]">
                <FindingsFeed
                  findings={filteredFindings}
                  allFindings={payload.findings}
                  selectedFinding={selectedFinding}
                  category={category}
                  severity={severity}
                  onCategoryChange={setCategory}
                  onSeverityChange={setSeverity}
                  onClearFilters={clearFilters}
                  onSelect={handleSelect}
                />
              </div>
            </div>
          </div>
        </main>
      )}

      <footer className={`${MAX_WIDTH} pb-8 pt-2 text-[11px] text-muted`}>
        PRISM · deterministic forensic engine · every amount is computed, not estimated.
      </footer>

      <EvidenceInspector
        finding={selectedFinding}
        findings={payload?.findings ?? []}
        onClose={() => setSelectedId(null)}
        onSelect={handleSelect}
      />

      <UploadDrawer
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={handleUploaded}
      />

      {toast && (
        <div
          role="status"
          className="animate-fade-in fixed bottom-4 left-1/2 z-40 max-w-[92vw] -translate-x-1/2 rounded-lg border border-brand-line bg-surface px-4 py-2.5 text-xs font-medium text-ink shadow-lg"
        >
          {toast}
        </div>
      )}
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <main className={`${MAX_WIDTH} space-y-4 py-5`} aria-label="Loading audit">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((item) => (
          <div
            key={item}
            className="h-[118px] animate-pulse rounded-xl border border-line bg-surface"
          />
        ))}
      </div>
      <div className="grid gap-4 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          <div className="h-[520px] animate-pulse rounded-xl border border-line bg-surface" />
          <div className="grid gap-4 md:grid-cols-2">
            <div className="h-[228px] animate-pulse rounded-xl border border-line bg-surface" />
            <div className="h-[228px] animate-pulse rounded-xl border border-line bg-surface" />
          </div>
        </div>
        <div className="h-[520px] animate-pulse rounded-xl border border-line bg-surface xl:col-span-1" />
      </div>
    </main>
  );
}
