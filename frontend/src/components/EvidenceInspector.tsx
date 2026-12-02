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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="w-full max-w-5xl max-h-[90vh] rounded-xl bg-slate-900 border border-slate-700 overflow-hidden flex flex-col">
        <div className="flex items-center justify-between border-b border-slate-700 p-4">
          <h3 className="text-lg font-semibold">Evidence Inspector — {finding.finding_id}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-white text-2xl">×</button>
        </div>
        <div className="flex-1 overflow-auto p-4 space-y-4">
          <div className="grid lg:grid-cols-2 gap-6">
            <div>
              <h4 className="font-medium mb-2">Invoice Image with Bounding Box</h4>
              <div className="relative bg-slate-800 rounded-lg overflow-hidden">
                <img
                  ref={imgRef}
                  src={imgSrc}
                  alt={finding.evidence_doc_id}
                  className="w-full"
                  onLoad={handleImageLoad}
                />
                {hasBbox && imgLoaded && bboxStyle && (
                  <div
                    className="absolute border-2 border-rose-500 bg-rose-500/10"
                    style={bboxStyle}
                  />
                )}
              </div>
            </div>
            <div className="space-y-3">
              <h4 className="font-medium">Audit Breakdown</h4>
              <dl className="space-y-2 text-sm">
                <dt className="text-slate-400">Category</dt>
                <dd>{finding.category.replace(/_/g, " ")}</dd>
                <dt className="text-slate-400">Severity</dt>
                <dd className="capitalize">{finding.severity}</dd>
                <dt className="text-slate-400">Recoverable</dt>
                <dd className="font-bold text-emerald-400">
                  {finding.recoverable_amount_inr > 0 ? formatINR(finding.recoverable_amount_inr) : "Compliance only"}
                </dd>
                <dt className="text-slate-400">Statutory Reference</dt>
                <dd className="text-slate-300">{finding.statutory_reference}</dd>
                <dt className="text-slate-400">Evidence Document</dt>
                <dd className="font-mono text-xs">{finding.evidence_doc_id}</dd>
                <dt className="text-slate-400">GSTIN Status</dt>
                <dd className="text-slate-300">{finding.category === "cancelled_gstin" ? "CANCELLED (invoice dated after GSTIN cancellation)" : "ACTIVE"}</dd>
                <dt className="text-slate-400">GSTR-2B Match</dt>
                <dd className="text-slate-300">{finding.category === "blocked_itc_missing_gstr2b" ? "MISSING — vendor omitted from GSTR-2B" : "Present"}</dd>
                <dt className="text-slate-400">Billed Rate vs Statutory</dt>
                <dd className="text-slate-300">{finding.category === "hsn_overcharge" ? "Vendor billed higher than statutory HSN rate" : "N/A"}</dd>
              </dl>
              <a
                href={pdfUrl}
                download
                className="inline-flex items-center gap-2 mt-4 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500"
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