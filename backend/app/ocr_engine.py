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
# Explicit tax rate pattern (CGST / SGST / IGST percentage)
TAX_RATE_PATTERN = re.compile(r"(?:CGST|SGST|IGST|Tax\s*Rate|Rate)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)
SUPPLIER_PREFIX_PATTERN = re.compile(r"^(?:Vendor|Supplier)\s*[:\-]?\s*", re.IGNORECASE)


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

    # Extract GSTINs. In a tax invoice the buyer (Deccan) is often printed first,
    # so pick the first GSTIN that is not ours as the supplier.
    DECCAN_GSTIN = "36AABCD4821M1ZL"
    gstins = list(dict.fromkeys(GSTIN_PATTERN.findall(full_text)))
    supplier_gstin = next((g for g in gstins if g != DECCAN_GSTIN), gstins[0] if gstins else "UNKNOWN00000000")
    recipient_gstin = DECCAN_GSTIN if DECCAN_GSTIN in gstins else (gstins[1] if len(gstins) > 1 else DECCAN_GSTIN)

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
        tax_rate_matches = TAX_RATE_PATTERN.findall(row_text)

        if hsn_match and len(numbers) >= 4:
            hs_code = hsn_match.group(1).replace(".", "")
            try:
                # Numbers order: qty, rate, taxable, ..., total
                vals = [float(n.replace(",", "")) for n in numbers]
                # Find a plausible tax rate (0, 5, 12, 18, 28) among the numbers or explicit tax rate pattern
                explicit_rate = float(tax_rate_matches[0]) if tax_rate_matches else None
                rate = explicit_rate if explicit_rate is not None else next((v for v in vals if v in (0, 5, 12, 18, 28)), 18)
                # The largest number on the row is the tax-inclusive line total.
                # Derive taxable value from it instead of guessing a second number.
                sorted_vals = sorted(vals, reverse=True)
                total = sorted_vals[0] if sorted_vals else 0
                taxable = round(total / (1 + rate / 100.0), 2) if total else 0.0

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

    # Vertical key-value fallback parser when line_items is empty (stacked bills)
    if not line_items:
        fallback_hsn = None
        fallback_taxable = 0.0
        fallback_tax_rate = 18.0
        fallback_total = 0.0
        fallback_desc = "Stacked bill item"
        fallback_bbox = []

        for item in ocr_items:
            text = item["text"].strip()
            h_match = HSN_PATTERN.search(text)
            if h_match and not fallback_hsn:
                fallback_hsn = h_match.group(1).replace(".", "")
                fallback_bbox = item["bbox"]
            t_match = TAX_RATE_PATTERN.search(text)
            if t_match:
                try:
                    fallback_tax_rate = float(t_match.group(1))
                except ValueError:
                    pass

        nums_all = []
        for item in ocr_items:
            nums = AMOUNT_PATTERN.findall(item["text"])
            for n in nums:
                try:
                    val = float(n.replace(",", ""))
                    if val > 0:
                        nums_all.append(val)
                except ValueError:
                    pass

        if fallback_hsn and nums_all:
            nums_sorted = sorted(nums_all, reverse=True)
            fallback_total = nums_sorted[0]
            fallback_taxable = round(fallback_total / (1 + fallback_tax_rate / 100.0), 2)
            tax_amt = round(fallback_total - fallback_taxable, 2)
            cgst = round(tax_amt / 2, 2)
            sgst = round(tax_amt - cgst, 2)
            line_items.append(LineItem(
                hs_code=fallback_hsn,
                description=fallback_desc,
                quantity=1,
                unit_price=fallback_taxable,
                tax_rate_percent=fallback_tax_rate,
                taxable_amount=fallback_taxable,
                cgst_amount=cgst,
                sgst_amount=sgst,
                igst_amount=0,
                total_amount=fallback_total,
                bbox=fallback_bbox if fallback_bbox else [0, 0, 100, 100],
            ))

    # Extract invoice number and date
    inv_num_match = re.search(r"(?:Invoice\s*No[.:]?\s*)([\w/\-]+)", full_text, re.IGNORECASE)
    inv_num = inv_num_match.group(1) if inv_num_match else f"OCR-{doc_id}"
    date_match = re.search(
        r"(?:Date[.:]?\s*)(\d{2}[-/]\d{2}[-/]\d{4}|\d{4}[-/]\d{2}[-/]\d{2})",
        full_text,
        re.IGNORECASE,
    )
    inv_date = date_match.group(1) if date_match else "01-10-2025"

    # Supplier name: the nearest non-address line above the supplier GSTIN.
    # A typical invoice prints: supplier name / address / "GSTIN: ..." — so the
    # line immediately above the GSTIN is often the address, not the name.
    supplier_name = "Unknown Vendor"
    gstin_item = next((item for item in ocr_items if supplier_gstin in item["text"]), None)
    if gstin_item is not None:
        gx1, gy1, gx2, _ = gstin_item["bbox"]
        candidates = [
            item
            for item in ocr_items
            if item is not gstin_item
            and item["bbox"][3] <= gy1 + 2
            and item["bbox"][1] >= gy1 - 240
            and item["bbox"][0] < gx2
            and item["bbox"][2] > gx1
        ]
        candidates.sort(key=lambda item: item["bbox"][1], reverse=True)
        address_words = (
            "hyderabad", "telangana", "road", "street", "plot", "h.no", "floor",
            "building", "nagar", "colony", "industrial", "estate", "phase",
        )
        for item in candidates:
            text = item["text"].strip()
            text = SUPPLIER_PREFIX_PATTERN.sub("", text).strip()
            lowered = text.lower()
            if (
                not text
                or "gstin" in lowered
                or "bill to" in lowered
                or "billed to" in lowered
                or "tax invoice" in lowered
                or "taxinvoice" in lowered
            ):
                continue
            if any(word in lowered for word in address_words):
                continue
            if any(char.isdigit() for char in text):
                continue
            if len(text) < 3:
                continue
            supplier_name = text[:60]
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
