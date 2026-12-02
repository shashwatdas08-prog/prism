"use client";

import { useState, useRef, useCallback } from "react";
import { uploadInvoices } from "@/lib/api";

interface UploadDrawerProps {
  open: boolean;
  onClose: () => void;
  onUploaded: (payload: any) => void;
}

const ACCEPTED_TYPES = {
  "image/png": ".png",
  "image/jpeg": ".jpg,.jpeg",
  "application/pdf": ".pdf",
  "text/csv": ".csv",
};

export function UploadDrawer({ open, onClose, onUploaded }: UploadDrawerProps) {
  const [files, setFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    const droppedFiles = Array.from(e.dataTransfer.files);
    const validFiles = droppedFiles.filter(f => Object.keys(ACCEPTED_TYPES).some(t => f.type === t || f.name.endsWith(ACCEPTED_TYPES[t as keyof typeof ACCEPTED_TYPES])));
    if (validFiles.length !== droppedFiles.length) {
      setError("Some files were rejected (accepted: PNG, JPG, PDF, CSV)");
    }
    setFiles(prev => [...prev, ...validFiles]);
  }, []);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFiles = Array.from(e.target.files || []);
    const validFiles = selectedFiles.filter(f => Object.keys(ACCEPTED_TYPES).some(t => f.type === t || f.name.endsWith(ACCEPTED_TYPES[t as keyof typeof ACCEPTED_TYPES])));
    if (validFiles.length !== selectedFiles.length) {
      setError("Some files were rejected (accepted: PNG, JPG, PDF, CSV)");
    }
    setFiles(prev => [...prev, ...validFiles]);
    e.target.value = "";
  };

  const removeFile = (index: number) => {
    setFiles(prev => prev.filter((_, i) => i !== index));
  };

  const handleUpload = async () => {
    if (files.length === 0) return;
    setUploading(true);
    setProgress(0);
    setError(null);
    try {
      const payload = await uploadInvoices(files);
      setProgress(100);
      onUploaded(payload);
      onClose();
      setFiles([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="w-full max-w-2xl rounded-2xl bg-white border border-card-border overflow-hidden flex flex-col">
        <div className="flex items-center justify-between border-b border-card-border p-4">
          <h3 className="text-lg font-semibold text-slate-900">Upload Invoices &amp; CSVs</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700 text-2xl">×</button>
        </div>
        <div className="p-4 space-y-4">
          <div
            className="border-2 border-dashed border-card-border rounded-xl p-8 text-center transition-colors hover:border-cobalt-500"
            onDragOver={e => e.preventDefault()}
            onDragLeave={e => e.preventDefault()}
            onDrop={handleDrop}
          >
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".png,.jpg,.jpeg,.pdf,.csv"
              onChange={handleFileSelect}
              className="hidden"
            />
            <div className="space-y-2">
              <svg className="w-12 h-12 mx-auto text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
              </svg>
              <p className="text-slate-600">Drag &amp; drop invoice images (PNG/JPG), PDFs, or CSV files</p>
              <p className="text-xs text-slate-400">or click to browse</p>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="mt-4 inline-flex items-center gap-2 rounded-lg bg-cobalt-600 px-4 py-2 text-sm font-semibold text-white hover:bg-cobalt-500"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" /></svg>
                Choose Files
              </button>
            </div>
          </div>

          {files.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-sm font-medium text-slate-700">Selected Files ({files.length})</h4>
              <div className="space-y-1 max-h-48 overflow-y-auto">
                {files.map((file, i) => (
                  <div key={`${file.name}-${i}`} className="flex items-center justify-between p-2 bg-slate-50 border border-card-border rounded-lg">
                    <div className="flex items-center gap-2 min-w-0">
                      <svg className="w-5 h-5 text-cobalt-500" fill="currentColor" viewBox="0 0 24 24">
                        <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
                        <path d="M14 2v6h6" />
                      </svg>
                      <div className="min-w-0">
                        <p className="text-sm font-medium truncate">{file.name}</p>
                        <p className="text-xs text-slate-400">{(file.size / 1024).toFixed(1)} KB</p>
                      </div>
                    </div>
                    <button
                      onClick={() => removeFile(i)}
                      className="text-slate-400 hover:text-crimson-500"
                    >
                      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" /></svg>
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {error && (
            <div className="p-3 rounded-lg bg-crimson-50 border border-crimson-200 text-crimson-700 text-sm">
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              onClick={onClose}
              disabled={uploading}
              className="rounded-lg bg-slate-100 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-200 transition disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              onClick={handleUpload}
              disabled={uploading || files.length === 0}
              className="rounded-lg bg-cobalt-600 px-6 py-2 text-sm font-semibold text-white hover:bg-cobalt-500 transition disabled:opacity-50"
            >
              {uploading ? (
                <>
                  <svg className="w-4 h-4 mr-2 animate-spin" fill="none" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" /><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" /></svg>
                  Uploading... {progress}%
                </>
              ) : (
                `Analyze ${files.length} file${files.length !== 1 ? "s" : ""}`
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}