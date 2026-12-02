"use client";

import { useEffect, useState, useCallback } from "react";
import { useAudit } from "@/hooks/useAudit";
import { KpiHeader } from "@/components/KpiHeader";
import { ForensicGraph } from "@/components/ForensicGraph";
import { FindingsFeed } from "@/components/FindingsFeed";
import { EvidenceInspector } from "@/components/EvidenceInspector";
import { UploadDrawer } from "@/components/UploadDrawer";
import { formatINR } from "@/lib/format";
import { SummaryKPIs, ForensicFinding, GraphPayload } from "@/types/api";

function Dashboard() {
  const { payload, loading, error, loadSample, uploadFiles, refresh } = useAudit();
  const [selectedFinding, setSelectedFinding] = useState<ForensicFinding | null>(null);
  const [uploadDrawerOpen, setUploadDrawerOpen] = useState(false);

  const handleUploaded = useCallback((newPayload: any) => {
    // The upload endpoint returns a fresh GraphPayload
    setUploadDrawerOpen(false);
  }, []);

  useEffect(() => {
    loadSample();
  }, [loadSample]);

  if (!payload && !loading && error) {
    return (
      <div className="flex h-screen items-center justify-center bg-slate-950 text-center px-4">
        <div className="space-y-4">
          <div className="text-rose-400 text-4xl">⚠️</div>
          <h2 className="text-2xl font-bold text-slate-100">Backend Unreachable</h2>
          <p className="text-slate-400 max-w-md">
            Could not load the sample audit. Ensure the FastAPI backend is running at
            <code className="bg-slate-800 px-1.5 py-0.5 rounded text-sky-300">http://localhost:8000</code>
          </p>
          <button
            onClick={loadSample}
            className="mt-4 inline-flex items-center gap-2 rounded bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (loading && !payload) {
    return (
      <div className="flex h-screen items-center justify-center bg-slate-950">
        <div className="space-y-4 text-center text-slate-400">
          <div className="w-10 h-10 border-4 border-sky-600 border-t-transparent rounded-full animate-spin mx-auto"></div>
          <p>Loading PRISM forensic engine…</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-40 border-b border-slate-800 bg-slate-950/80 backdrop-blur-sm">
        <div className="mx-auto max-w-7xl px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-sky-500 to-sky-700 flex items-center justify-center">
              <svg className="w-5 h-5 text-white" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm-1-13h2v6h-2zm0 8h2v2h-2z"/></svg>
            </div>
            <span className="text-xl font-bold tracking-tight">PRISM</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setUploadDrawerOpen(true)}
              className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500 transition"
            >
              <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" /></svg>
              Upload Invoices
            </button>
            <button
              onClick={refresh}
              disabled={loading}
              className="rounded-lg bg-slate-800 px-4 py-2 text-sm font-medium text-slate-300 hover:bg-slate-700 transition disabled:opacity-50"
            >
              {loading ? "Loading…" : "Refresh Sample Audit"}
            </button>
          </div>
        </div>
      </header>

      {payload && (
      <main className="mx-auto max-w-7xl px-4 py-6 space-y-8">
        <KpiHeader kpis={payload.summary_kpis} findings={payload.findings} />

        <div className="grid lg:grid-cols-3 gap-6">
          <section className="lg:col-span-2 space-y-6">
            <ForensicGraph payload={payload} onFocusNode={setSelectedFinding} />
          </section>
          <aside className="space-y-6">
            <FindingsFeed findings={payload.findings} onSelect={setSelectedFinding} />
          </aside>
        </div>
      </main>
      )}

      {selectedFinding && (
        <EvidenceInspector finding={selectedFinding} onClose={() => setSelectedFinding(null)} />
      )}
      <UploadDrawer open={uploadDrawerOpen} onClose={() => setUploadDrawerOpen(false)} onUploaded={handleUploaded} />
    </div>
  );
}

export default function Home() {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-950 antialiased">
        <Dashboard />
      </body>
    </html>
  );
}