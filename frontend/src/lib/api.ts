const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

import type { GraphPayload } from "@/types/api";

export function apiUrl(path: string): string {
  return `${BASE}${path}`;
}

export async function fetchSampleAudit(): Promise<GraphPayload> {
  const res = await fetch(apiUrl("/api/audit/sample"));
  if (!res.ok) throw new Error(`Backend returned ${res.status}`);
  return res.json();
}

export async function uploadInvoices(files: File[]): Promise<GraphPayload> {
  const form = new FormData();
  for (const f of files) form.append("files", f);
  const res = await fetch(apiUrl("/api/audit/upload"), { method: "POST", body: form });
  if (!res.ok) throw new Error(`Upload failed: ${res.status}`);
  return res.json();
}

export function documentImageUrl(docId: string): string {
  return apiUrl(`/api/documents/${encodeURIComponent(docId)}/image`);
}

export function noticePdfUrl(findingId: string): string {
  return apiUrl(`/api/notice/${encodeURIComponent(findingId)}/pdf`);
}

export { GraphPayload };
