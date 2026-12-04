"use client";

import { useCallback, useState } from "react";
import { fetchSampleAudit, uploadInvoices, type GraphPayload } from "@/lib/api";

export function useAudit() {
  const [payload, setPayload] = useState<GraphPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSample = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchSampleAudit();
      setPayload(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load audit");
    } finally {
      setLoading(false);
    }
  }, []);

  const uploadFiles = useCallback(async (files: File[]) => {
    setLoading(true);
    setError(null);
    try {
      const data = await uploadInvoices(files);
      setPayload(data);
      return data;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const applyPayload = useCallback((data: GraphPayload) => {
    setPayload(data);
    setError(null);
  }, []);

  const refresh = useCallback(() => loadSample(), [loadSample]);

  return { payload, loading, error, loadSample, uploadFiles, applyPayload, refresh };
}
