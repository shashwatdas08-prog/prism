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

from app.graph_engine import (
    DECCAN_GSTIN,
    DECCAN_NAME,
    ForensicEngine,
    IMAGES_DIR,
    SAMPLE_DIR,
    document_stem,
    unique_recoverable,
)
from app.ocr_engine import ingest_files
from app.report_gen import generate_notice_pdf
from app.schemas import (
    ExtractedDocument,
    ForensicFinding,
    GraphEdge,
    GraphNode,
    GraphPayload,
    HSN_SLABS,
    SummaryKPIs,
)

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
_last_payload: GraphPayload | None = None

# Uploaded invoice images are kept so the X-Ray viewer can show them.
UPLOADS_DIR = SAMPLE_DIR.parent / "uploads"


def _persist_upload_image(source: Path, invoice_number: str) -> None:
    """Store an uploaded invoice as a PNG in data/uploads for the X-Ray viewer."""
    try:
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        destination = UPLOADS_DIR / f"{document_stem(invoice_number)}.png"
        if source.suffix.lower() == ".pdf":
            import pypdfium2 as pdfium

            pdf = pdfium.PdfDocument(str(source))
            page = pdf[0]
            page.render(scale=2.0).to_pil().convert("RGB").save(destination)
        else:
            from PIL import Image

            Image.open(source).convert("RGB").save(destination)
    except Exception:
        # A missing preview must never fail the audit itself.
        pass


def _document_tax(doc: ExtractedDocument) -> float:
    return round(doc.total_cgst + doc.total_sgst + doc.total_igst, 2)


def _payload_from_documents(docs: list[ExtractedDocument]) -> GraphPayload:
    """Build a frontend payload from uploaded invoices."""
    deccan_id = "NODE-UP-0001"
    nodes = [
        GraphNode(
            node_id=deccan_id,
            gstin=DECCAN_GSTIN,
            name=DECCAN_NAME,
            node_type="company",
            metadata={"gstin_status": "ACTIVE"},
        )
    ]
    edges: list[GraphEdge] = []
    findings: list[ForensicFinding] = []
    supplier_nodes: dict[str, str] = {}

    for doc in docs:
        supplier_gstin = doc.supplier_gstin or "UNKNOWN"
        if supplier_gstin not in supplier_nodes:
            node_id = f"NODE-UP-{len(supplier_nodes) + 2:04d}"
            supplier_nodes[supplier_gstin] = node_id
            nodes.append(
                GraphNode(
                    node_id=node_id,
                    gstin=supplier_gstin,
                    name=doc.supplier_name or supplier_gstin,
                    node_type="vendor",
                    metadata={"gstin_status": "ACTIVE"},
                )
            )

        invoice_number = doc.invoice_number or doc.doc_id
        line_items = [
            {
                "hs_code": li.hs_code,
                "description": li.description,
                "tax_rate": li.tax_rate_percent,
                "taxable": li.taxable_amount,
                "cgst": li.cgst_amount,
                "sgst": li.sgst_amount,
                "igst": li.igst_amount,
                "total": li.total_amount,
            }
            for li in doc.line_items
        ]
        tax = _document_tax(doc)
        edges.append(
            GraphEdge(
                source=supplier_nodes[supplier_gstin],
                target=deccan_id,
                edge_type="invoice",
                amount_inr=round(doc.total_amount, 2),
                invoice_date=doc.invoice_date,
                doc_id=invoice_number,
                metadata={
                    "taxable_inr": round(doc.total_taxable, 2),
                    "tax_inr": tax,
                    "hs_codes": [li.hs_code for li in doc.line_items],
                    "line_items": line_items,
                    "source_file": doc.source_file,
                },
            )
        )

        for idx, li in enumerate(doc.line_items):
            statutory = HSN_SLABS.get(li.hs_code) or HSN_SLABS.get(li.hs_code[:4])
            if not statutory or li.tax_rate_percent <= statutory["rate_percent"] + 1e-9:
                continue
            excess = li.tax_rate_percent - statutory["rate_percent"]
            overcharge = round(li.taxable_amount * excess / 100.0, 2)
            billed_tax = round(li.taxable_amount * li.tax_rate_percent / 100.0, 2)
            legal_tax = round(li.taxable_amount * statutory["rate_percent"] / 100.0, 2)
            findings.append(
                ForensicFinding(
                    finding_id=f"FND-OCR-{doc.doc_id}-{idx:02d}",
                    severity="high",
                    category="hsn_overcharge",
                    recoverable_amount_inr=overcharge,
                    billed_tax_inr=billed_tax,
                    legal_tax_inr=legal_tax,
                    exposure_inr=overcharge,
                    involved_node_ids=[supplier_nodes[supplier_gstin], deccan_id],
                    evidence_doc_id=invoice_number,
                    evidence_bbox=li.bbox,
                    statutory_reference=(
                        f"CGST Act s.12; HSN {li.hs_code} statutory rate "
                        f"{statutory['rate_percent']}%"
                    ),
                    explanation=(
                        f"Uploaded invoice {invoice_number} from "
                        f"{doc.supplier_name} ({supplier_gstin}) bills GST at "
                        f"{li.tax_rate_percent}% on HSN {li.hs_code} "
                        f"(statutory: {statutory['rate_percent']}%). "
                        f"Overcharge: ₹{overcharge:,.2f}"
                    ),
                    recommended_action=(
                        "Issue a debit note to the vendor for the excess tax and "
                        "adjust ITC in GSTR-3B."
                    ),
                )
            )

    total_taxable = round(sum(doc.total_taxable for doc in docs), 2)
    total_tax = round(sum(_document_tax(doc) for doc in docs), 2)
    summary = SummaryKPIs(
        total_invoices=len(docs),
        total_vendors=len(supplier_nodes),
        total_taxable_inr=total_taxable,
        total_tax_inr=total_tax,
        findings_count=len(findings),
        total_recoverable_inr=unique_recoverable(findings),
        circular_exposure_inr=0,
        blocked_itc_inr=0,
        critical_findings=sum(1 for f in findings if f.severity == "critical"),
        high_findings=sum(1 for f in findings if f.severity == "high"),
    )

    return GraphPayload(
        nodes=nodes,
        edges=edges,
        findings=findings,
        summary_kpis=summary,
        dataset_label=(
            f"Uploaded audit · {len(docs)} invoice{'s' if len(docs) != 1 else ''}"
            " · OCR extraction"
        ),
        is_demo=False,
    )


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
    """Upload invoice images/PDFs, OCR them, and run the forensic checks."""
    global _last_payload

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
                raise HTTPException(status_code=413, detail=f"{f.filename} exceeds the 10 MB limit")
            dest = tmp_dir / f.filename.replace("/", "_").replace("\\", "_")
            with open(dest, "wb") as out:
                shutil.copyfileobj(f.file, out)

            suffix = dest.suffix.lower()
            if suffix in (".png", ".jpg", ".jpeg", ".pdf"):
                invoice_paths.append(dest)
            # CSVs are intentionally ignored: the current engine cross-references
            # the built-in GSTR-2B/bank data and cannot yet analyse arbitrary CSVs.

        if not invoice_paths:
            raise HTTPException(status_code=400, detail="No invoice images/PDFs found in upload")

        try:
            docs = ingest_files(invoice_paths)
        except ImportError as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "OCR engine is not installed on the server. "
                    "Install rapidocr-onnxruntime and pypdfium2 to analyse uploads."
                ),
            ) from exc

        for doc, source in zip(docs, invoice_paths):
            _persist_upload_image(source, doc.invoice_number or doc.doc_id)

        payload = _payload_from_documents(docs)
        _last_payload = payload
        return payload


@app.get("/api/documents/{doc_id:path}/image")
def get_document_image(doc_id: str):
    """Serve the rendered invoice PNG for a sample or uploaded document."""
    if ".." in doc_id:
        raise HTTPException(status_code=400, detail="Invalid document id")
    # doc_id may be an invoice number like "INV/25-26/910"
    safe_name = document_stem(doc_id)
    image_path = IMAGES_DIR / f"{safe_name}.png"
    if not image_path.exists():
        image_path = UPLOADS_DIR / f"{safe_name}.png"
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

    pools = [p for p in (_sample_payload, _last_payload) if p is not None]
    finding = next(
        (f for pool in pools for f in pool.findings if f.finding_id == finding_id),
        None,
    )
    if not finding:
        raise HTTPException(status_code=404, detail=f"Finding not found: {finding_id}")

    out_dir = SAMPLE_DIR / "notices"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / f"{finding_id.replace('/', '_')}.pdf"
    generate_notice_pdf(finding, pdf_path)
    return FileResponse(pdf_path, media_type="application/pdf", filename=pdf_path.name)









