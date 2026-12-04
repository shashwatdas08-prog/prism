"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { uploadInvoicesWithProgress } from "@/lib/api";
import { formatBytes } from "@/lib/format";
import type { GraphPayload } from "@/types/api";

interface UploadDrawerProps {
  open: boolean;
  onClose: () => void;
  onUploaded: (payload: GraphPayload) => void;
}

type Phase = "idle" | "uploading" | "analysing" | "done" | "error";

const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED_EXTENSIONS = new Set(["png", "jpg", "jpeg", "pdf"]);
const ALLOWED_TYPES = new Set(["image/png", "image/jpeg", "application/pdf"]);
const STAGES = [
  "Reading invoices",
  "Extracting line items and tax",
  "Checking statutory HSN rates",
  "Preparing findings",
];

function extensionOf(name: string): string {
  return name.split(".").pop()?.toLowerCase() ?? "";
}

function validate(file: File): string | null {
  if (!ALLOWED_EXTENSIONS.has(extensionOf(file.name)) && !ALLOWED_TYPES.has(file.type)) {
    return "not a PNG, JPG or PDF";
  }
  if (file.size > MAX_BYTES) return "larger than 10 MB";
  return null;
}

export function UploadDrawer({ open, onClose, onUploaded }: UploadDrawerProps) {
  const [files, setFiles] = useState<File[]>([]);
  const [phase, setPhase] = useState<Phase>("idle");
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const busy = phase === "uploading" || phase === "analysing";

  const reset = useCallback(() => {
    setFiles([]);
    setPhase("idle");
    setProgress(0);
    setStage(0);
    setError(null);
    setDragging(false);
  }, []);

  const close = useCallback(() => {
    if (busy) return;
    onClose();
    reset();
  }, [busy, onClose, reset]);

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) close();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, busy, close]);

  useEffect(() => {
    if (phase !== "analysing") return;
    const timer = window.setInterval(() => {
      setStage((current) => Math.min(current + 1, STAGES.length - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [phase]);

  const addFiles = useCallback((incoming: File[]) => {
    if (incoming.length === 0) return;
    const accepted: File[] = [];
    const rejected: string[] = [];

    for (const file of incoming) {
      const reason = validate(file);
      if (reason) {
        rejected.push(`${file.name} (${reason})`);
        continue;
      }
      accepted.push(file);
    }

    setFiles((current) => {
      const seen = new Set(current.map((file) => `${file.name}:${file.size}:${file.lastModified}`));
      const fresh = accepted.filter(
        (file) => !seen.has(`${file.name}:${file.size}:${file.lastModified}`),
      );
      return [...current, ...fresh];
    });

    setError(
      rejected.length > 0
        ? `${rejected.length} file${rejected.length === 1 ? "" : "s"} rejected: ${rejected
            .slice(0, 3)
            .join(", ")}${rejected.length > 3 ? "…" : ""}`
        : null,
    );
  }, []);

  const handleDrop = (event: React.DragEvent) => {
    event.preventDefault();
    setDragging(false);
    addFiles(Array.from(event.dataTransfer.files));
  };

  const handleSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    addFiles(Array.from(event.target.files ?? []));
    event.target.value = "";
  };

  const start = async () => {
    if (files.length === 0 || busy) return;
    setPhase("uploading");
    setProgress(0);
    setStage(0);
    setError(null);

    try {
      const payload = await uploadInvoicesWithProgress(files, (fraction) => {
        setProgress(Math.round(fraction * 100));
        if (fraction >= 0.999) setPhase("analysing");
      });
      setPhase("done");
      window.setTimeout(() => {
        onUploaded(payload);
        onClose();
        reset();
      }, 700);
    } catch (uploadError) {
      setPhase("error");
      setError(uploadError instanceof Error ? uploadError.message : "Upload failed");
    }
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button
        type="button"
        className="absolute inset-0 bg-ink/30 backdrop-blur-[1px]"
        onClick={close}
        aria-label="Close upload dialog"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="upload-title"
        className="animate-fade-in relative flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-2xl"
      >
        <header className="flex items-start justify-between gap-3 border-b border-line p-4">
          <div>
            <h2 id="upload-title" className="text-base font-semibold text-ink">
              Upload invoices
            </h2>
            <p className="mt-0.5 text-xs text-muted">
              PNG, JPG or PDF · up to 10 MB per file. Automated extraction reads each invoice.
            </p>
          </div>
          <button
            type="button"
            onClick={close}
            disabled={busy}
            className="rounded-md border border-line p-1.5 text-muted transition hover:bg-surface-muted hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
            aria-label="Close upload dialog"
          >
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {(phase === "idle" || phase === "error") && (
            <>
              <div
                onDragOver={(event) => {
                  event.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={(event) => {
                  event.preventDefault();
                  setDragging(false);
                }}
                onDrop={handleDrop}
                className={`rounded-xl border-2 border-dashed p-6 text-center transition ${
                  dragging ? "border-brand bg-brand-soft" : "border-line bg-surface-muted"
                }`}
              >
                <input
                  ref={inputRef}
                  type="file"
                  multiple
                  accept=".png,.jpg,.jpeg,.pdf"
                  onChange={handleSelect}
                  className="hidden"
                />
                <span className="mx-auto grid h-11 w-11 place-items-center rounded-full border border-line bg-surface text-brand">
                  <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4m0 0L8 8m4-4l4 4M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" />
                  </svg>
                </span>
                <p className="mt-3 text-sm font-medium text-ink">
                  Drop invoice images or PDFs here
                </p>
                <p className="mt-1 text-xs text-muted">or choose files from your computer</p>
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  className="mt-3 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink-soft hover:border-line-strong"
                >
                  Choose files
                </button>
              </div>

              <p className="mt-2 text-[11px] text-muted">
                CSV files are not analysed yet, so they are not accepted here.
              </p>

              {files.length > 0 && (
                <div className="mt-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted">
                      Ready to analyse
                    </h3>
                    <span className="text-[11px] text-muted">{files.length} file{files.length === 1 ? "" : "s"}</span>
                  </div>
                  <ul className="mt-2 space-y-1.5">
                    {files.map((file, index) => (
                      <li
                        key={`${file.name}-${file.size}-${index}`}
                        className="flex items-center justify-between gap-3 rounded-lg border border-line bg-surface p-2.5"
                      >
                        <div className="flex min-w-0 items-center gap-2">
                          <span className="grid h-8 w-8 shrink-0 place-items-center rounded-md bg-brand-soft text-brand">
                            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}>
                              <path strokeLinecap="round" strokeLinejoin="round" d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8l-5-5zM14 3v5h5" />
                            </svg>
                          </span>
                          <div className="min-w-0">
                            <p className="truncate text-xs font-medium text-ink">{file.name}</p>
                            <p className="text-[10px] tabular-nums text-muted">{formatBytes(file.size)}</p>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => setFiles((current) => current.filter((_, i) => i !== index))}
                          className="rounded p-1 text-muted hover:bg-surface-muted hover:text-danger"
                          aria-label={`Remove ${file.name}`}
                        >
                          <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                            <path strokeLinecap="round" d="M6 6l12 12M18 6L6 18" />
                          </svg>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {error && (
                <div className="mt-3 rounded-lg border border-danger-line bg-danger-soft p-3 text-xs text-danger">
                  {error}
                </div>
              )}
            </>
          )}

          {(phase === "uploading" || phase === "analysing" || phase === "done") && (
            <div>
              <div className="rounded-lg border border-line bg-surface-muted p-4">
                <div className="flex items-center justify-between gap-3 text-xs">
                  <span className="font-medium text-ink">
                    {phase === "uploading"
                      ? "Uploading files"
                      : phase === "analysing"
                        ? "Analysing documents"
                        : "Audit ready"}
                  </span>
                  <span className="tabular-nums text-muted">
                    {phase === "uploading" ? `${progress}%` : phase === "done" ? "Done" : "Working…"}
                  </span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-line">
                  {phase === "uploading" ? (
                    <div
                      className="h-2 rounded-full bg-brand transition-[width] duration-200"
                      style={{ width: `${Math.max(progress, 3)}%` }}
                    />
                  ) : phase === "done" ? (
                    <div className="h-2 w-full rounded-full bg-brand" />
                  ) : (
                    <div className="progress-indeterminate h-2 w-1/3 rounded-full bg-brand" />
                  )}
                </div>
                <p className="mt-2 text-[11px] leading-5 text-muted">
                  {phase === "uploading"
                    ? "Real transfer progress, measured in bytes."
                    : phase === "done"
                      ? "Findings are being loaded into the dashboard."
                      : "The server returns one result when analysis finishes. This bar shows activity, not a fake percentage."}
                </p>
              </div>

              <ol className="mt-4 space-y-2">
                {STAGES.map((label, index) => {
                  const complete = phase === "done" || index < stage;
                  const active = phase !== "done" && index === stage;
                  return (
                    <li key={label} className="flex items-center gap-2.5 text-xs">
                      <span
                        className={`grid h-5 w-5 shrink-0 place-items-center rounded-full border text-[10px] font-semibold ${
                          complete
                            ? "border-brand bg-brand text-white"
                            : active
                              ? "border-brand bg-brand-soft text-brand"
                              : "border-line bg-surface text-muted"
                        }`}
                      >
                        {complete ? (
                          <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3}>
                            <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                          </svg>
                        ) : (
                          index + 1
                        )}
                      </span>
                      <span className={complete || active ? "text-ink" : "text-muted"}>{label}</span>
                      {active && phase === "analysing" && (
                        <span className="ml-auto text-[10px] text-muted">in progress</span>
                      )}
                    </li>
                  );
                })}
              </ol>

              {error && (
                <div className="mt-3 rounded-lg border border-danger-line bg-danger-soft p-3 text-xs text-danger">
                  {error}
                </div>
              )}
            </div>
          )}
        </div>

        <footer className="flex items-center justify-between gap-3 border-t border-line p-3">
          <p className="text-[11px] text-muted">
            {busy
              ? "Keep this window open while the engine works."
              : "Processed by your own PRISM server. No third-party AI service is called."}
          </p>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={close}
              disabled={busy}
              className="rounded-lg border border-line px-3 py-1.5 text-xs font-medium text-ink-soft hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-40"
            >
              {phase === "error" ? "Close" : "Cancel"}
            </button>
            {(phase === "idle" || phase === "error") && (
              <button
                type="button"
                onClick={start}
                disabled={files.length === 0}
                className="rounded-lg bg-brand px-4 py-1.5 text-xs font-semibold text-white hover:bg-brand-strong disabled:cursor-not-allowed disabled:opacity-40"
              >
                {phase === "error" ? "Try again" : `Analyse ${files.length} file${files.length === 1 ? "" : "s"}`}
              </button>
            )}
          </div>
        </footer>
      </div>
    </div>
  );
}
