const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

import type { GraphPayload } from "@/types/api";

export function apiUrl(path: string): string {
  return `${BASE}${path}`;
}

export async function fetchSampleAudit(): Promise<GraphPayload> {
  const res = await fetch(apiUrl("/api/audit/sample"), { cache: "no-store" });
  if (!res.ok) throw new Error(`Backend returned ${res.status}`);
  return res.json();
}

export async function uploadInvoices(files: File[]): Promise<GraphPayload> {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  const res = await fetch(apiUrl("/api/audit/upload"), { method: "POST", body: form });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Upload failed (${res.status})`);
  }
  return res.json();
}

/**
 * Upload with real byte-level progress. XHR is used because fetch has no
 * upload-progress event. The bar only reports the transfer, never analysis.
 */
export function uploadInvoicesWithProgress(
  files: File[],
  onProgress: (fraction: number) => void,
): Promise<GraphPayload> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiUrl("/api/audit/upload"));
    xhr.responseType = "json";

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(xhr.response as GraphPayload);
        return;
      }
      const detail =
        (xhr.response && typeof xhr.response === "object" && "detail" in xhr.response
          ? String((xhr.response as { detail: unknown }).detail)
          : null) || `Upload failed (${xhr.status})`;
      reject(new Error(detail));
    };

    xhr.onerror = () => reject(new Error("Network error while uploading. Is the backend running?"));
    xhr.onabort = () => reject(new Error("Upload cancelled"));

    const form = new FormData();
    for (const file of files) form.append("files", file);
    xhr.send(form);
  });
}

export function documentImageUrl(docId: string): string {
  // Keep path separators so the FastAPI {doc_id:path} route matches, but encode
  // each segment safely.
  const encoded = docId.split("/").map(encodeURIComponent).join("/");
  return apiUrl(`/api/documents/${encoded}/image`);
}

export function noticePdfUrl(findingId: string): string {
  return apiUrl(`/api/notice/${encodeURIComponent(findingId)}/pdf`);
}

export type { GraphPayload };
