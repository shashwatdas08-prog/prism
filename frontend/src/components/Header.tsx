"use client";

import { useState } from "react";
import type { GraphPayload, ForensicFinding } from "@/types/api";

interface HeaderProps {
  payload: GraphPayload | null;
  loading: boolean;
  searchQuery: string;
  onSearchChange: (query: string) => void;
  onRunSample: () => void;
  isEmptyWorkspace: boolean;
  onOpenUpload: () => void;
  onScrollTop: () => void;
}

export function Header({
  payload,
  loading,
  searchQuery,
  onSearchChange,
  onRunSample,
  isEmptyWorkspace,
  onOpenUpload,
  onScrollTop,
}: HeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur">
      <div className="mx-auto w-full max-w-[1440px] px-4 lg:px-8">
        <div className="flex h-14 items-center justify-between gap-4">
          {/* Logo / Brand */}
          <button
            type="button"
            onClick={onScrollTop}
            className="flex items-center gap-2.5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2 rounded-md"
          >
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-brand text-white">
              <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 3l9 17H3L12 3z" />
                <path strokeLinecap="round" d="M12 3v17M8.2 16.2h7.6" />
              </svg>
            </span>
            <div className="min-w-0">
              <span className="block text-[13px] font-semibold leading-4 tracking-tight text-ink">
                PRISM
              </span>
              <span className="block text-[11px] leading-4 text-muted">
                Forensic GST &amp; ITC Intelligence
              </span>
            </div>
          </button>

          {/* GSTIN Search / Filter input */}
          <div className="hidden flex-1 max-w-md mx-4 md:block">
            <div className="relative">
              <span className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none text-muted">
                <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                  <circle cx="11" cy="11" r="8" />
                  <line x1="21" y1="21" x2="16.65" y2="16.65" />
                </svg>
              </span>
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder="Search GSTIN, invoice ID, vendor name, or finding..."
                className="w-full rounded-lg border border-line bg-surface-muted/60 pl-9 pr-4 py-1.5 text-xs text-ink placeholder:text-muted focus:bg-surface focus:border-brand focus:outline-none focus:ring-1 focus:ring-brand"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => onSearchChange("")}
                  className="absolute inset-y-0 right-0 flex items-center pr-2.5 text-muted hover:text-ink"
                  title="Clear search"
                >
                  <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                    <line x1="18" y1="6" x2="6" y2="18" />
                    <line x1="6" y1="6" x2="18" y2="18" />
                  </svg>
                </button>
              )}
            </div>
          </div>

          {/* Navigation and Actions */}
          <div className="hidden items-center gap-2 lg:flex">
            <div className="flex items-center rounded-lg border border-line bg-surface-muted p-0.5">
              <button
                type="button"
                aria-current="page"
                className="rounded-md border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink shadow-sm"
              >
                Workbench
              </button>
              <button
                type="button"
                disabled
                title="Not available in this build"
                className="cursor-not-allowed rounded-md px-3 py-1.5 text-xs font-medium text-muted/50"
              >
                Audit ledger
              </button>
            </div>

            {payload && (
              <span
                className={`hidden items-center rounded-full border px-2.5 py-1 text-[11px] font-medium xl:inline-flex ${
                  payload.is_demo
                    ? "border-brand-line bg-brand-soft text-brand-strong"
                    : "border-warning-line bg-warning-soft text-warning"
                }`}
              >
                {payload.is_demo ? "Demo case" : "Uploaded"}
              </span>
            )}

            <button
              type="button"
              onClick={onRunSample}
              disabled={loading}
              className="inline-flex h-8 items-center rounded-md border border-line bg-surface px-3 text-xs font-medium text-ink-soft transition hover:bg-surface-muted disabled:cursor-wait disabled:opacity-60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
            >
              {loading && payload ? "Refreshing…" : "Run sample"}
            </button>

            <button
              type="button"
              onClick={onOpenUpload}
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-brand px-3 text-xs font-semibold text-white transition hover:bg-brand-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
            >
              <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4m0 0L8 8m4-4l4 4M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" />
              </svg>
              Upload invoices
            </button>
          </div>

          {/* Mobile menu button */}
          <div className="flex items-center gap-2 lg:hidden">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="rounded-lg border border-line p-2 text-ink hover:bg-surface-muted"
            >
              <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                <line x1="3" y1="12" x2="21" y2="12" />
                <line x1="3" y1="6" x2="21" y2="6" />
                <line x1="3" y1="18" x2="21" y2="18" />
              </svg>
            </button>
          </div>
        </div>

        {/* Mobile search bar row */}
        <div className="pb-3 md:hidden">
          <div className="relative">
            <span className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none text-muted">
              <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                <circle cx="11" cy="11" r="8" />
                <line x1="21" y1="21" x2="16.65" y2="16.65" />
              </svg>
            </span>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search GSTIN, invoice ID, vendor..."
              className="w-full rounded-lg border border-line bg-surface-muted/60 pl-9 pr-4 py-1.5 text-xs text-ink placeholder:text-muted focus:bg-surface focus:border-brand focus:outline-none"
            />
          </div>
        </div>

        {/* Mobile dropdown menu */}
        {mobileMenuOpen && (
          <div className="border-t border-line py-3 space-y-2 lg:hidden">
            <div className="flex flex-col gap-1">
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false);
                  onRunSample();
                }}
                className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-left text-xs font-semibold text-ink"
              >
                Run sample audit
              </button>
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false);
                  onOpenUpload();
                }}
                className="w-full rounded-lg bg-brand px-3 py-2 text-left text-xs font-semibold text-white"
              >
                Upload invoices
              </button>
            </div>
          </div>
        )}
      </div>
    </header>
  );
}
