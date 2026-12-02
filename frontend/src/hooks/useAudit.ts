"use client";

import { useState, useCallback } from "react";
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
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setLoading(false);
    }
  }, []);

  const refresh = useCallback(() => loadSample(), [loadSample]);

  return { payload, loading, error, loadSample, uploadFiles, refresh };
}