"use client";

import { useEffect, useRef, useState } from "react";
import { ForensicFinding } from "@/types/api";
import { documentImageUrl, noticePdfUrl } from "@/lib/api";
import { formatINR } from "@/lib/format";

interface EvidenceInspectorProps {
  finding: ForensicFinding;
  onClose: () => void;
}

export function EvidenceInspector({ finding, onClose }: EvidenceInspectorProps) {
  const imgSrc = documentImageUrl(finding.evidence_doc_id);
  const pdfUrl = noticePdfUrl(finding.finding_id);
  const imgRef = useRef<HTMLImageElement>(null);
  const [imgLoaded, setImgLoaded] = useState(false);
  const [scale, setScale] = useState({ x: 1, y: 1 });
  const [naturalSize, setNaturalSize] = useState({ width: 0, height: 0 });

  useEffect(() => {
    if (imgRef.current?.complete) {
      setImgLoaded(true);
      setNaturalSize({ width: imgRef.current.naturalWidth, height: imgRef.current.naturalHeight });
    }
  }, []);

  const handleImageLoad = () => {
    if (imgRef.current) {
      setImgLoaded(true);
      setNaturalSize({ width: imgRef.current.naturalWidth, height: imgRef.current.naturalHeight });
    }
  };

  const handleResize = () => {
    if (!imgRef.current || !naturalSize.width) return;
    const rect = imgRef.current.getBoundingClientRect();
    setScale({
      x: rect.width / naturalSize.width,
      y: rect.height / naturalSize.height,
    });
  };

  useEffect(() => {
    window.addEventListener("resize", handleResize);
    handleResize();
    return () => window.removeEventListener("resize", handleResize);
  }, [naturalSize]);

  const bbox = finding.evidence_bbox;
  const hasBbox = bbox.length === 4;
  const bboxStyle = hasBbox && scale.x > 0 && scale.y > 0 ? {
    left: bbox[0] * scale.x,
    top: bbox[1] * scale.y,
    width: (bbox[2] - bbox[0]) * scale.x,
    height: (bbox[3] - bbox[1]) * scale.y,
  } : undefined;

  const categoryLabels: Record<string, string> = {
    circular_trading: "Circular Trading",
    hsn_overcharge: "HSN Overcharge",
    blocked_itc_missing_gstr2b: "Blocked ITC / Missing GSTR-2B",
    cancelled_gstin: "Cancelled GSTIN",
    split_invoice_evasion: "Split Invoice Evasion",
    fuzzy_duplicate: "Fuzzy Duplicate",
  };

  const severityColor: Record<string, string> = {
    critical: "bg-crimson-50 text-crimson-700 border-crimson-200",
    high: "bg-amber-50 text-amber-700 border-amber-200",
    medium: "bg-sky-50 text-sky-700 border-sky-200",
    low: "bg-slate-50 text-slate-600 border-slate-200",
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="w-full max-w-5xl max-h-[90vh] rounded-2xl bg-white border border-card-border overflow-hidden flex flex-col">
        <div className="flex items-center justify-between border-b border-card-border p-4">
          <h3 className="text-lg font-semibold text-slate-900">Evidence Inspector — {finding.finding_id}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700 text-2xl">×</button>
        </div>
        <div className="flex-1 overflow-auto p-4 space-y-4">
          <div className="grid lg:grid-cols-2 gap-6">
            <div>
              <h4 className="font-medium text-slate-900 mb-2">Invoice Image with Bounding Box</h4>
              <div className="relative bg-slate-50 rounded-xl overflow-hidden">
                <img
                  ref={imgRef}
                  src={imgSrc}
                  alt={finding.evidence_doc_id}
                  className="w-full"
                  onLoad={handleImageLoad}
                />
                {hasBbox && imgLoaded && bboxStyle && (
                  <div
                    className="absolute border-2 border-crimson-500 bg-crimson-500/10"
                    style={bboxStyle}
                  />
                )}
              </div>
            </div>
            <div className="space-y-3">
              <h4 className="font-semibold text-slate-900">Audit Breakdown</h4>
              <dl className="space-y-2 text-sm">
                <div className="grid grid-cols-2 gap-2">
                  <dt className="text-slate-500">Category</dt>
                  <dd className="font-medium text-slate-900">{categoryLabels[finding.category] || finding.category}</dd>
                  <dt className="text-slate-500">Severity</dt>
                  <dd className="font-medium capitalize text-slate-900">{finding.severity}</dd>
                  <dt className="text-slate-500">Recoverable</dt>
                  <dd className="font-bold text-emerald-700 tabular-nums">
                    {finding.recoverable_amount_inr > 0 ? formatINR(finding.recoverable_amount_inr) : "Compliance only"}
                  </dd>
                  <dt className="text-slate-500">Statutory Reference</dt>
                  <dd className="text-slate-700 text-sm">{finding.statutory_reference}</dd>
                  <dt className="text-slate-500">Evidence Document</dt>
                  <dd className="font-mono text-xs text-slate-700">{finding.evidence_doc_id}</dd>
                  <dt className="text-slate-500">GSTIN Status</dt>
                  <dd className="text-slate-700">{finding.category === "cancelled_gstin" ? "CANCELLED (invoice dated after GSTIN cancellation)" : "ACTIVE"}</dd>
                  <dt className="text-slate-500">GSTR-2B Match</dt>
                  <dd className="text-slate-700">{finding.category === "blocked_itc_missing_gstr2b" ? "MISSING — vendor omitted from GSTR-2B" : "Present"}</dd>
                  <dt className="text-slate-500">Billed Rate vs Statutory</dt>
                  <dd className="text-slate-700">{finding.category === "hsn_overcharge" ? "Vendor billed higher than statutory HSN rate" : "N/A"}</dd>
                </div>
              </dl>
              <a
                href={pdfUrl}
                download
                className="inline-flex items-center gap-2 mt-4 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500 transition"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
                Download Legal Debit Note (PDF)
              </a>
              <p className="text-xs text-slate-500 mt-2">{finding.explanation}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}