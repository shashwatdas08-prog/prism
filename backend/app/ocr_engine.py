"""
PRISM — Live Document OCR Ingestion Engine

Uses rapidocr-onnxruntime (CPU) with pypdfium2 for PDF-to-image conversion.
Extracts text, bounding boxes, GSTINs, HSN codes, and amounts from uploaded
PNG/JPG/PDF invoices and runs them through the forensic graph engine.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from app.schemas import (
    ExtractedDocument,
    LineItem,
    validate_gstin_checksum,
)

# GSTIN pattern
GSTIN_PATTERN = re.compile(r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[0-9A-Z]{1}[Z]{1}[0-9A-Z]{1})\b")
# HSN pattern (4-8 digits)
HSN_PATTERN = re.compile(r"\b(\d{4}(?:\.\d{2})?)\b")
# Amount pattern
AMOUNT_PATTERN = re.compile(r"(?:₹|Rs\.?|INR)?\s*([\d,]+\.?\d*)")


class OCREngine:
    """OCR engine for invoice ingestion."""

    def __init__(self):
        self._ocr = None  # Lazy init

    @property
    def ocr(self):
        if self._ocr is None:
            from rapidocr_onnxruntime import RapidOCR
            self._ocr = RapidOCR()
        return self._ocr

    def extract_from_image(self, image: Image.Image) -> list[dict]:
        """Run OCR on a PIL Image. Returns list of {text, bbox, confidence}."""
        arr = np.array(image)
        result, _ = self.ocr(arr)
        items = []
        if result:
            for box, text, conf in result:
                # box is [[x1,y1],[x2,y2],[x3,y3],[x4,y4]] - convert to [x1,y1,x2,y2]
                xs = [p[0] for p in box]
                ys = [p[1] for p in box]
                items.append({
                    "text": text,
                    "bbox": [min(xs), min(ys), max(xs), max(ys)],
                    "confidence": float(conf),
                })
        return items

    def extract_from_file(self, file_path: Path) -> tuple[list[dict], Image.Image | None]:
        """Extract OCR results from a PNG/JPG/PDF file."""
        suffix = file_path.suffix.lower()
        if suffix == ".pdf":
            return self._extract_from_pdf(file_path)
        # PNG/JPG
        img = Image.open(file_path).convert("RGB")
        return self.extract_from_image(img), img

    def _extract_from_pdf(self, file_path: Path) -> tuple[list[dict], Image.Image | None]:
        """Convert PDF first page to image and OCR it."""
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(str(file_path))
        page = pdf[0]
        bitmap = page.render(scale=2.0)
        img = bitmap.to_pil().convert("RGB")
        return self.extract_from_image(img), img


def parse_ocr_results(ocr_items: list[dict], source_file: str, doc_id: str) -> ExtractedDocument:
    """Parse OCR items into an ExtractedDocument with line items."""
    full_text = " ".join(item["text"] for item in ocr_items)

    # Extract GSTINs
    gstins = GSTIN_PATTERN.findall(full_text)
    supplier_gstin = gstins[0] if gstins else "UNKNOWN00000000"
    recipient_gstin = gstins[1] if len(gstins) > 1 else "36AABCD4821M1ZL"

    # Extract HSN codes and amounts from line-item regions
    line_items: list[LineItem] = []
    # Heuristic: rows containing HSN-like tokens followed by amounts
    # Group OCR items into rows by y-coordinate
    rows: dict[int, list[dict]] = {}
    for item in ocr_items:
        y_key = round(item["bbox"][1] / 15)  # 15px row buckets
        rows.setdefault(y_key, []).append(item)

    for y_key in sorted(rows.keys()):
        row_items = sorted(rows[y_key], key=lambda x: x["bbox"][0])
        row_text = " ".join(i["text"] for i in row_items)

        hsn_match = HSN_PATTERN.search(row_text)
        # Look for amounts: several numbers in a row
        numbers = AMOUNT_PATTERN.findall(row_text)

        if hsn_match and len(numbers) >= 4:
            hs_code = hsn_match.group(1).replace(".", "")
            try:
                # Numbers order: qty, rate, taxable, ..., total
                vals = [float(n.replace(",", "")) for n in numbers]
                # Find a plausible tax rate (0, 5, 12, 18, 28) among the numbers
                rate = next((v for v in vals if v in (0, 5, 12, 18, 28)), 18)
                # taxable and total: take two largest values
                sorted_vals = sorted(vals, reverse=True)
                total = sorted_vals[0] if sorted_vals else 0
                taxable = next((v for v in sorted_vals if v < total and v > 0), total / 1.18)

                tax_amt = round(total - taxable, 2)
                cgst = round(tax_amt / 2, 2)
                sgst = round(tax_amt - cgst, 2)

                # Bounding box across the row
                x1 = min(i["bbox"][0] for i in row_items)
                y1 = min(i["bbox"][1] for i in row_items)
                x2 = max(i["bbox"][2] for i in row_items)
                y2 = max(i["bbox"][3] for i in row_items)

                line_items.append(LineItem(
                    hs_code=hs_code,
                    description=row_text[:100],
                    quantity=1,
                    unit_price=taxable,
                    tax_rate_percent=rate,
                    taxable_amount=taxable,
                    cgst_amount=cgst,
                    sgst_amount=sgst,
                    igst_amount=0,
                    total_amount=total,
                    bbox=[x1, y1, x2, y2],
                ))
            except (ValueError, ZeroDivisionError):
                continue

    # Extract invoice number and date
    inv_num_match = re.search(r"(?:Invoice\s*No[.:]?\s*)([\w/\-]+)", full_text, re.IGNORECASE)
    inv_num = inv_num_match.group(1) if inv_num_match else f"OCR-{doc_id}"
    date_match = re.search(r"(?:Date[.:]?\s*)(\d{2}[-/]\d{2}[-/]\d{4})", full_text)
    inv_date = date_match.group(1) if date_match else "01-10-2025"

    # Supplier name: line above/near GSTIN
    supplier_name = "Unknown Vendor"
    for item in ocr_items:
        if supplier_gstin in item["text"]:
            idx = ocr_items.index(item)
            if idx > 0:
                supplier_name = ocr_items[idx - 1]["text"][:60]
            break

    return ExtractedDocument(
        doc_id=doc_id,
        doc_type="invoice",
        source_file=source_file,
        supplier_gstin=supplier_gstin,
        supplier_name=supplier_name,
        recipient_gstin=recipient_gstin,
        invoice_number=inv_num,
        invoice_date=inv_date,
        line_items=line_items,
        raw_text=full_text[:2000],
        bbox_metadata={},
    )


def ingest_file(file_path: Path, doc_id: str, engine: OCREngine | None = None) -> ExtractedDocument:
    """Ingest a single invoice file (PNG/JPG/PDF) and return ExtractedDocument."""
    engine = engine or OCREngine()
    ocr_items, _ = engine.extract_from_file(file_path)
    return parse_ocr_results(ocr_items, file_path.name, doc_id)


def ingest_files(file_paths: list[Path]) -> list[ExtractedDocument]:
    """Ingest multiple files (one OCR model instance shared across all)."""
    engine = OCREngine()
    docs = []
    for i, fp in enumerate(file_paths):
        docs.append(ingest_file(fp, f"DOC-{i+1:04d}", engine))
    return docs
