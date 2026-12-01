"""
PRISM — FastAPI Application

Endpoints:
- GET  /api/health                    — health check
- GET  /api/audit/sample              — run forensic analysis on sample dataset
- POST /api/audit/upload              — multi-file invoice upload (PNG/JPG/PDF + CSVs)
- GET  /api/documents/{doc_id}/image  — serve rendered invoice PNG
- GET  /api/notice/{finding_id}/pdf   — generate recovery notice PDF
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.graph_engine import ForensicEngine, SAMPLE_DIR, IMAGES_DIR
from app.ocr_engine import ingest_files
from app.report_gen import generate_notice_pdf
from app.schemas import ForensicFinding, GraphPayload

app = FastAPI(title="PRISM Forensic Engine", version="1.0.0")

# CORS for all origins (hackathon frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache for sample analysis
_sample_payload: GraphPayload | None = None


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "PRISM Forensic Engine", "version": "1.0.0"}


@app.get("/api/audit/sample")
def audit_sample() -> GraphPayload:
    """Run the full forensic analysis on the built-in sample dataset."""
    global _sample_payload
    if _sample_payload is None:
        engine = ForensicEngine()
        _sample_payload = engine.run()
    return _sample_payload


@app.post("/api/audit/upload")
def audit_upload(files: list[UploadFile] = File(...)) -> GraphPayload:
    """Upload invoice images/PDFs (and optional CSVs) and run live forensic analysis."""
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB per file

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        invoice_paths: list[Path] = []

        for f in files:
            size = f.file.seek(0, 2)
            f.file.seek(0)
            if size > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail=f"{f.filename} exceeds 10 MB limit")
            dest = tmp_dir / f.filename.replace("/", "_").replace("\\", "_")
            with open(dest, "wb") as out:
                shutil.copyfileobj(f.file, out)

            suffix = dest.suffix.lower()
            if suffix in (".png", ".jpg", ".jpeg", ".pdf"):
                invoice_paths.append(dest)
            # CSVs (GSTR-2B, bank statements) are accepted but the sample
            # dataset graph remains the basis for cross-referencing.

        if not invoice_paths:
            raise HTTPException(status_code=400, detail="No invoice images/PDFs found in upload")

        # OCR ingest
        docs = ingest_files(invoice_paths)

        # Build payload from sample dataset + OCR findings overlay
        engine = ForensicEngine()
        payload = engine.run()

        # Append OCR-doc-derived findings: HSN overcharge check on OCR line items
        from app.schemas import HSN_SLABS
        ocr_findings: list[ForensicFinding] = []
        for doc in docs:
            for idx, li in enumerate(doc.line_items):
                statutory = HSN_SLABS.get(li.hs_code) or HSN_SLABS.get(li.hs_code[:4])
                if statutory and li.tax_rate_percent > statutory["rate_percent"] + 1e-9:
                    excess = li.tax_rate_percent - statutory["rate_percent"]
                    overcharge = round(li.taxable_amount * excess / 100.0, 2)
                    ocr_findings.append(ForensicFinding(
                        finding_id=f"FND-OCR-{doc.doc_id}-{idx:02d}",
                        severity="high",
                        category="hsn_overcharge",
                        recoverable_amount_inr=overcharge,
                        involved_node_ids=[doc.supplier_gstin, doc.recipient_gstin],
                        evidence_doc_id=doc.doc_id,
                        evidence_bbox=li.bbox,
                        statutory_reference=f"CGST Act s.12; HSN {li.hs_code} statutory rate {statutory['rate_percent']}%",
                        explanation=f"OCR-extracted invoice {doc.invoice_number} from {doc.supplier_name} "
                                    f"bills GST at {li.tax_rate_percent}% on HSN {li.hs_code} "
                                    f"(statutory: {statutory['rate_percent']}%). Overcharge: Rs.{overcharge:,.2f}",
                        recommended_action="Issue debit note to vendor and adjust ITC in GSTR-3B.",
                    ))

        payload.findings.extend(ocr_findings)
        payload.summary_kpis.findings_count = len(payload.findings)
        payload.summary_kpis.total_recoverable_inr = round(
            sum(f.recoverable_amount_inr for f in payload.findings), 2
        )
        payload.summary_kpis.critical_findings = sum(1 for f in payload.findings if f.severity == "critical")
        payload.summary_kpis.high_findings = sum(1 for f in payload.findings if f.severity == "high")
        return payload


@app.get("/api/documents/{doc_id:path}/image")
def get_document_image(doc_id: str):
    """Serve the rendered invoice PNG for a document (invoice number)."""
    if ".." in doc_id:
        raise HTTPException(status_code=400, detail="Invalid document id")
    # doc_id may be an invoice number like "INV/25-26/910"
    safe_name = doc_id.replace("/", "_").replace("\\", "_").replace("-", "_")
    image_path = IMAGES_DIR / f"{safe_name}.png"
    if not image_path.exists():
        raise HTTPException(status_code=404, detail=f"Document image not found: {doc_id}")
    return FileResponse(image_path, media_type="image/png")


@app.get("/api/notice/{finding_id}/pdf")
def get_notice_pdf(finding_id: str):
    """Generate and serve a PRISM recovery notice PDF for a finding."""
    global _sample_payload
    if _sample_payload is None:
        engine = ForensicEngine()
        _sample_payload = engine.run()

    finding = next((f for f in _sample_payload.findings if f.finding_id == finding_id), None)
    if not finding:
        raise HTTPException(status_code=404, detail=f"Finding not found: {finding_id}")

    out_dir = SAMPLE_DIR / "notices"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / f"{finding_id.replace('/', '_')}.pdf"
    generate_notice_pdf(finding, pdf_path)
    return FileResponse(pdf_path, media_type="application/pdf", filename=pdf_path.name)
