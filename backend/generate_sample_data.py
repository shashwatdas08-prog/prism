#!/usr/bin/env python
"""
PRISM — Deterministic Synthetic Trap Generator

Generates a realistic Indian MSME dataset for Deccan Precision Components Pvt Ltd
(GSTIN: 36AABCD4821M1Z8) across Q3 FY2025-26 (Oct-Dec 2025).

35 clean baseline invoices + 7 planted forensic traps with known exact discrepancies.
Renders high-resolution PNG tax invoices with exact pixel bounding boxes.
"""
from __future__ import annotations

import csv
import json
import os
import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

# ============================================================================
# CONFIGURATION & CONSTANTS
# ============================================================================

SEED = 42
random.seed(SEED)

OUTPUT_DIR = Path(__file__).parent / "data" / "sample"
INVOICES_DIR = OUTPUT_DIR / "invoices"
IMAGES_DIR = OUTPUT_DIR / "images"
GSTR2B_DIR = OUTPUT_DIR / "gstr2b"
BANK_DIR = OUTPUT_DIR / "bank"

for d in [OUTPUT_DIR, INVOICES_DIR, IMAGES_DIR, GSTR2B_DIR, BANK_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Company constants
def _gstin(base14: str) -> str:
    """Official GSTIN checksum: ISO-7064 MOD 37-36 with digit folding."""
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    s, factor = 0, 1
    for ch in base14:
        d = factor * chars.index(ch)
        s += d // 36 + d % 36
        factor = 2 if factor == 1 else 1
    return base14 + chars[(36 - s % 36) % 36]

DECCAN_GSTIN = _gstin("36AABCD4821M1Z")
DECCAN_NAME = "Deccan Precision Components Pvt Ltd"
DECCAN_ADDR = "Plot 45, IDA Nacharam, Hyderabad - 500076, Telangana"
DECCAN_STATE = "Telangana"
DECCAN_STATE_CODE = "36"

FY_START = date(2025, 4, 1)
Q3_START = date(2025, 10, 1)
Q3_END = date(2025, 12, 31)

# Vendor pool for clean invoices
CLEAN_VENDORS = [
    (_gstin("36AAACV1234B1Z"), "Telangana Industrial Fasteners", "Plot 12, IDA Cherlapally, Hyderabad"),
    (_gstin("36AABCK5678D1Z"), "Kaveri Steel Supplies", "Sy No 89, Patancheru, Sangareddy"),
    (_gstin("36AACCN9876F1Z"), "Narmada Impex", "Industrial Estate, Jeedimetla, Hyderabad"),
    (_gstin("36AADCV4321G1Z"), "Vortex Alloys", "Phase III, IDA Balanagar, Hyderabad"),
    (_gstin("36AAECM2468H1Z"), "Kaveri Trading Co", "H.No 5-4-32, Secunderabad"),
    (_gstin("36AAFCP1357J1Z"), "Sri Venkateshwara Electricals", "Mallapur, Hyderabad"),
    (_gstin("36AAGCR9753K1Z"), "Prasad Hydraulics", "Balanagar, Hyderabad"),
    (_gstin("36AAHCS8642L1Z"), "Deccan Bearings", "Nacharam, Hyderabad"),
    (_gstin("36AAICS7531M1Z"), "Hyderabad Pneumatics", "Kukatpally, Hyderabad"),
    (_gstin("36AAJCT6420N1Z"), "Telangana Tools & Dies", "Sanathnagar, Hyderabad"),
]

# Trap-specific vendors (some overlap with clean)
TRAP_VENDORS = {
    "vortex": (_gstin("36AADCV4321G1Z"), "Vortex Alloys", "Phase III, IDA Balanagar, Hyderabad"),
    "kaveri_t": (_gstin("36AAECM2468H1Z"), "Kaveri Trading Co", "H.No 5-4-32, Secunderabad"),
    "narmada": (_gstin("36AACCN9876F1Z"), "Narmada Impex", "Industrial Estate, Jeedimetla, Hyderabad"),
    "medical_vendor": (_gstin("36AAMCV1111A1Z"), "MediCare Surgicals", "Ameerpet, Hyderabad"),
    "grain_vendor": (_gstin("36AAGCV2222B1Z"), "Annapurna Grains", "Koti, Hyderabad"),
    "fasteners_vendor": (_gstin("36AAACV1234B1Z"), "Telangana Industrial Fasteners", "Plot 12, IDA Cherlapally, Hyderabad"),
    "cancelled_vendor": (_gstin("36AACCV9999C1Z"), "Cancelled Steel Traders", "Old City, Hyderabad"),
    "split_vendor": (_gstin("36AASCV5555D1Z"), "Split Invoice Traders", "Begumpet, Hyderabad"),
    "fuzzy_vendor": (_gstin("36AAFCV7777E1Z"), "Fuzzy Billers", "Somajiguda, Hyderabad"),
}

# HSN codes with statutory rates
HSN_RATES = {
    "7308": 18,    # Steel structures
    "7318": 18,    # Fasteners
    "8471": 18,    # IT hardware
    "8504": 18,    # Transformers/inverters
    "9983": 18,    # IT services
    "3004": 12,    # Medicaments
    "1006": 5,     # Rice
    "8703": 28,    # Passenger vehicles (blocked)
}


# ============================================================================
# UTILITIES
# ============================================================================

def generate_invoice_number(prefix: str, seq: int) -> str:
    return f"{prefix}{seq:03d}"


def random_date_in_q3() -> date:
    days = (Q3_END - Q3_START).days
    return Q3_START + timedelta(days=random.randint(0, days))


def format_inr(amount: float) -> str:
    """Format amount as Indian Rupees with commas."""
    return f"₹{amount:,.2f}"


def compute_tax(taxable: float, rate: float) -> tuple[float, float, float]:
    """Compute CGST, SGST, IGST. Assume intrastate for Telangana."""
    if rate == 0:
        return 0.0, 0.0, 0.0
    half = rate / 2.0
    cgst = round(taxable * half / 100.0, 2)
    sgst = round(taxable * half / 100.0, 2)
    return cgst, sgst, 0.0


# ============================================================================
# INVOICE RENDERING WITH PILLow
# ============================================================================

@dataclass
class BBox:
    x1: float
    y1: float
    x2: float
    y2: float

    def to_list(self) -> list[float]:
        return [self.x1, self.y1, self.x2, self.y2]


class InvoiceRenderer:
    """Renders professional GST tax invoices as PNG with bbox metadata."""

    def __init__(self, width: int = 1200, height: int = 1600):
        self.width = width
        self.height = height
        self.margin = 60
        self.bboxes: dict[str, BBox] = {}
        self._y = self.margin

        # Fonts
        try:
            self.font_title = ImageFont.truetype("arial.ttf", 28)
            self.font_header = ImageFont.truetype("arial.ttf", 18)
            self.font_body = ImageFont.truetype("arial.ttf", 14)
            self.font_small = ImageFont.truetype("arial.ttf", 11)
            self.font_bold = ImageFont.truetype("arialbd.ttf", 14)
            self.font_bold_large = ImageFont.truetype("arialbd.ttf", 18)
        except Exception:
            self.font_title = ImageFont.load_default()
            self.font_header = ImageFont.load_default()
            self.font_body = ImageFont.load_default()
            self.font_small = ImageFont.load_default()
            self.font_bold = ImageFont.load_default()
            self.font_bold_large = ImageFont.load_default()

    def _draw_text(self, draw: ImageDraw.Draw, x: int, y: int, text: str, font=None, fill="black") -> BBox:
        font = font or self.font_body
        bbox = draw.textbbox((x, y), text, font=font)
        draw.text((x, y), text, font=font, fill=fill)
        return BBox(bbox[0], bbox[1], bbox[2], bbox[3])

    def _draw_right_text(self, draw: ImageDraw.Draw, x: int, y: int, text: str, font=None, fill="black") -> BBox:
        font = font or self.font_body
        bbox = draw.textbbox((0, 0), text, font=font)
        w = bbox[2] - bbox[0]
        draw.text((x - w, y), text, font=font, fill=fill)
        return BBox(x - w, y, x, y + (bbox[3] - bbox[1]))

    def record_bbox(self, key: str, bbox: BBox):
        self.bboxes[key] = bbox

    def render(
        self,
        invoice_data: dict[str, Any],
        output_path: Path,
    ) -> dict[str, list[float]]:
        img = Image.new("RGB", (self.width, self.height), "white")
        draw = ImageDraw.Draw(img)
        self.bboxes = {}
        self._y = self.margin

        # ===== HEADER =====
        self._y += self._draw_text(draw, self.margin, self._y, "TAX INVOICE", self.font_title, "darkblue").y2 + 10
        self._draw_line(draw)

        # Company info (left) + GSTIN (right)
        left_x = self.margin
        right_x = self.width - self.margin

        self._y += 5
        self._draw_text(draw, left_x, self._y, DECCAN_NAME, self.font_bold_large)
        self._y += 28
        self._draw_text(draw, left_x, self._y, DECCAN_ADDR, self.font_small)
        self._y += 20
        gstin_bbox = self._draw_text(draw, left_x, self._y, f"GSTIN: {DECCAN_GSTIN}", self.font_bold)
        self.record_bbox("supplier_gstin", gstin_bbox)

        # Right side: Invoice details
        inv_date_str = invoice_data["invoice_date"]
        inv_no = invoice_data["invoice_number"]
        self._draw_right_text(draw, right_x, self.margin + 5, f"Invoice No: {inv_no}", self.font_bold)
        self._draw_right_text(draw, right_x, self.margin + 30, f"Date: {inv_date_str}", self.font_body)
        self._draw_right_text(draw, right_x, self.margin + 55, f"State: {DECCAN_STATE} ({DECCAN_STATE_CODE})", self.font_small)

        self._y = max(self._y, self.margin + 85) + 10
        self._draw_line(draw)

        # ===== PARTY DETAILS =====
        vendor = invoice_data["vendor"]
        self._draw_text(draw, left_x, self._y, "Bill To:", self.font_header)
        self._y += 25
        self._draw_text(draw, left_x, self._y, vendor["name"], self.font_bold)
        self._y += 22
        self._draw_text(draw, left_x, self._y, vendor["address"], self.font_small)
        self._y += 20
        vendor_gstin_bbox = self._draw_text(draw, left_x, self._y, f"GSTIN: {vendor['gstin']}", self.font_bold)
        self.record_bbox("vendor_gstin", vendor_gstin_bbox)
        self._y += 30

        # Place of supply
        self._draw_text(draw, left_x, self._y, f"Place of Supply: {DECCAN_STATE} ({DECCAN_STATE_CODE})", self.font_small)
        if invoice_data.get("e_way_bill_no"):
            self._draw_right_text(draw, right_x, self._y, f"e-Way Bill: {invoice_data['e_way_bill_no']}", self.font_bold)
        self._y += 30
        self._draw_line(draw)

        # ===== ITEM TABLE HEADER =====
        col_x = [self.margin, self.margin + 60, self.margin + 320, self.margin + 500, self.margin + 620, self.margin + 760, self.margin + 900]
        col_w = [55, 255, 175, 115, 135, 135, 135]
        headers = ["#", "Description", "HSN", "Qty", "Rate", "Tax%", "Amount"]

        table_top = self._y
        for i, (h, x, w) in enumerate(zip(headers, col_x, col_w)):
            bbox = self._draw_text(draw, x, self._y, h, self.font_bold)
            self.record_bbox(f"header_{h.lower().replace('%','pct').replace('#','num')}", bbox)
        self._y += 25
        self._draw_line(draw, table_top, self._y)

        # ===== ITEM ROWS =====
        for idx, item in enumerate(invoice_data["line_items"]):
            row_top = self._y
            # Row background for alternate rows
            if idx % 2 == 0:
                draw.rectangle([self.margin - 5, self._y - 2, self.width - self.margin + 5, self._y + 22], fill="#f8f8f8")

            self._draw_text(draw, col_x[0], self._y, str(idx + 1), self.font_body)
            desc_bbox = self._draw_text(draw, col_x[1], self._y, item["description"][:40], self.font_body)
            hs_bbox = self._draw_text(draw, col_x[2], self._y, item["hs_code"], self.font_body)
            self._draw_right_text(draw, col_x[3] + col_w[3], self._y, str(item["quantity"]), self.font_body)
            self._draw_right_text(draw, col_x[4] + col_w[4], self._y, format_inr(item["unit_price"]), self.font_body)
            rate_bbox = self._draw_right_text(draw, col_x[5] + col_w[5], self._y, f"{item['tax_rate']}%", self.font_bold)
            self._draw_right_text(draw, col_x[6] + col_w[6], self._y, format_inr(item["total"]), self.font_bold)

            # Record bboxes for line items (key for forensic highlighting)
            self.record_bbox(f"line_{idx}_desc", desc_bbox)
            self.record_bbox(f"line_{idx}_hsn", hs_bbox)
            self.record_bbox(f"line_{idx}_rate", rate_bbox)

            self._y += 25

        table_bottom = self._y
        self._draw_line(draw, table_top, table_bottom)

        # ===== TAX SUMMARY =====
        self._y += 15
        tax_summary = invoice_data["tax_summary"]
        summary_items = [
            ("Taxable Value", format_inr(tax_summary["taxable"])),
            ("CGST", format_inr(tax_summary["cgst"])),
            ("SGST", format_inr(tax_summary["sgst"])),
            ("IGST", format_inr(tax_summary["igst"])),
            ("Total Tax", format_inr(tax_summary["total_tax"])),
            ("Total Amount", format_inr(tax_summary["total_amount"])),
        ]

        for label, val in summary_items:
            self._draw_text(draw, self.width - self.margin - 300, self._y, label, self.font_body)
            bbox = self._draw_right_text(draw, right_x, self._y, val, self.font_bold if label == "Total Amount" else self.font_body)
            if label == "Total Amount":
                self.record_bbox("total_amount", bbox)
            self._y += 24

        # ===== BANK DETAILS =====
        self._y += 20
        self._draw_line(draw)
        self._draw_text(draw, left_x, self._y, "Bank Details:", self.font_header)
        self._y += 22
        self._draw_text(draw, left_x, self._y, "HDFC Bank, Nacharam Branch", self.font_small)
        self._y += 18
        self._draw_text(draw, left_x, self._y, "A/c: 50200012345678 | IFSC: HDFC0001234", self.font_small)

        # ===== FOOTER =====
        self._y = self.height - 80
        self._draw_line(draw)
        self._draw_text(draw, left_x, self._y, "Authorized Signatory", self.font_body)
        self._draw_right_text(draw, right_x, self._y, "Generated by PRISM", self.font_small, "gray")

        # Save image
        img.save(output_path, "PNG", dpi=(300, 300))

        # Convert bboxes to serializable format
        return {k: v.to_list() for k, v in self.bboxes.items()}

    def _draw_line(self, draw: ImageDraw.Draw, y1: int | None = None, y2: int | None = None):
        if y1 is None:
            y1 = self._y
        if y2 is None:
            y2 = self._y
        draw.line([(self.margin - 5, y1), (self.width - self.margin + 5, y2)], fill="#cccccc", width=1)


# ============================================================================
# DATA GENERATION
# ============================================================================

@dataclass
class Invoice:
    invoice_number: str
    invoice_date: date
    vendor_gstin: str
    vendor_name: str
    vendor_address: str
    recipient_gstin: str = DECCAN_GSTIN
    recipient_name: str = DECCAN_NAME
    recipient_address: str = DECCAN_ADDR
    line_items: list[dict] = field(default_factory=list)
    e_way_bill_no: str | None = None
    is_trap: bool = False
    trap_type: str | None = None

    def to_dict(self) -> dict:
        # Compute tax summary
        taxable = sum(li["taxable"] for li in self.line_items)
        cgst = sum(li["cgst"] for li in self.line_items)
        sgst = sum(li["sgst"] for li in self.line_items)
        igst = sum(li["igst"] for li in self.line_items)
        total_tax = cgst + sgst + igst
        total_amount = taxable + total_tax

        items_for_render = []
        for li in self.line_items:
            items_for_render.append({
                "description": li["description"],
                "hs_code": li["hs_code"],
                "quantity": li["quantity"],
                "unit_price": li["unit_price"],
                "tax_rate": li["tax_rate"],
                "taxable": li["taxable"],
                "cgst": li["cgst"],
                "sgst": li["sgst"],
                "igst": li["igst"],
                "total": li["total"],
            })

        return {
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date.isoformat(),
            "vendor": {
                "gstin": self.vendor_gstin,
                "name": self.vendor_name,
                "address": self.vendor_address,
            },
            "recipient": {
                "gstin": self.recipient_gstin,
                "name": self.recipient_name,
                "address": self.recipient_address,
            },
            "line_items": items_for_render,
            "e_way_bill_no": self.e_way_bill_no,
            "tax_summary": {
                "taxable": round(taxable, 2),
                "cgst": round(cgst, 2),
                "sgst": round(sgst, 2),
                "igst": round(igst, 2),
                "total_tax": round(total_tax, 2),
                "total_amount": round(total_amount, 2),
            },
            "is_trap": self.is_trap,
            "trap_type": self.trap_type,
        }


def make_line_item(
    hs_code: str,
    description: str,
    quantity: float,
    unit_price: float,
    tax_rate: float | None = None,
) -> dict:
    rate = tax_rate if tax_rate is not None else HSN_RATES.get(hs_code, 18)
    taxable = round(quantity * unit_price, 2)
    cgst, sgst, igst = compute_tax(taxable, rate)
    total = taxable + cgst + sgst + igst
    return {
        "hs_code": hs_code,
        "description": description,
        "quantity": quantity,
        "unit_price": unit_price,
        "tax_rate": rate,
        "taxable": taxable,
        "cgst": cgst,
        "sgst": sgst,
        "igst": igst,
        "total": round(total, 2),
    }


def generate_clean_invoices(count: int = 35) -> list[Invoice]:
    """Generate 35 clean baseline invoices."""
    invoices = []
    seq = 1

    for _ in range(count):
        vendor_gstin, vendor_name, vendor_addr = random.choice(CLEAN_VENDORS)
        inv_date = random_date_in_q3()
        inv_num = generate_invoice_number("INV/25-26/", seq)
        seq += 1

        # 2-4 line items per invoice
        num_items = random.randint(2, 4)
        items = []
        for _ in range(num_items):
            hs_code = random.choice(list(HSN_RATES.keys()))
            # Avoid blocked ITC in clean invoices
            if hs_code == "8703":
                hs_code = "7308"
            desc_map = {
                "7308": "Steel structural components",
                "7318": "Industrial fasteners - bolts & nuts",
                "8471": "Industrial PC / data logger",
                "8504": "Power transformer / inverter",
                "9983": "IT support services",
                "3004": "Industrial safety supplies",
                "1006": "Canteen rice supply",
            }
            items.append(make_line_item(
                hs_code=hs_code,
                description=desc_map.get(hs_code, "Industrial supplies"),
                quantity=random.randint(5, 100),
                unit_price=round(random.uniform(100, 5000), 2),
            ))

        invoices.append(Invoice(
            invoice_number=inv_num,
            invoice_date=inv_date,
            vendor_gstin=vendor_gstin,
            vendor_name=vendor_name,
            vendor_address=vendor_addr,
            line_items=items,
            e_way_bill_no=f"EWB{random.randint(1000000000, 9999999999)}" if sum(li["taxable"] for li in items) > 50000 else None,
        ))

    return invoices


# ============================================================================
# TRAP 1: Circular Trading Ring
# ============================================================================

def generate_circular_trading_trap() -> list[Invoice]:
    """
    4 entities: Vortex Alloys -> Kaveri Trading Co -> Narmada Impex -> Vortex Alloys
    + cross-billing into Deccan Precision
    Total: ₹14,60,000 circulating within 36 hours
    <2% margin retention, zero e-Way bills
    """
    invoices = []
    base_date = date(2025, 10, 15)  # Mid-Q3

    v_gstin, v_name, v_addr = TRAP_VENDORS["vortex"]
    k_gstin, k_name, k_addr = TRAP_VENDORS["kaveri_t"]
    n_gstin, n_name, n_addr = TRAP_VENDORS["narmada"]

    # Cycle: Vortex -> Kaveri -> Narmada -> Vortex
    # Each leg ~₹3.65L taxable, 18% GST = ₹65,700 tax per leg
    cycle_amount = 365000.00
    margin = 0.015  # 1.5% margin

    # Leg 1: Vortex -> Kaveri (Oct 15, 10:00)
    items1 = [make_line_item("7308", "Steel structures - circular leg 1", 50, 7300.0, 18)]
    items1[0]["taxable"] = cycle_amount
    items1[0]["cgst"], items1[0]["sgst"], _ = compute_tax(cycle_amount, 18)
    items1[0]["total"] = items1[0]["taxable"] + items1[0]["cgst"] + items1[0]["sgst"]
    invoices.append(Invoice(
        invoice_number="INV/25-26/900",
        invoice_date=base_date,
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        recipient_gstin=k_gstin,
        recipient_name=k_name,
        recipient_address=k_addr,
        line_items=items1,
        e_way_bill_no=None,  # NO e-Way bill
        is_trap=True,
        trap_type="circular_trading",
    ))

    # Leg 2: Kaveri -> Narmada (Oct 15, 14:00)
    items2 = [make_line_item("7308", "Steel structures - circular leg 2", 50, 7300.0, 18)]
    items2[0]["taxable"] = cycle_amount
    items2[0]["cgst"], items2[0]["sgst"], _ = compute_tax(cycle_amount, 18)
    items2[0]["total"] = items2[0]["taxable"] + items2[0]["cgst"] + items2[0]["sgst"]
    invoices.append(Invoice(
        invoice_number="INV/25-26/901",
        invoice_date=base_date,
        vendor_gstin=k_gstin,
        vendor_name=k_name,
        vendor_address=k_addr,
        recipient_gstin=n_gstin,
        recipient_name=n_name,
        recipient_address=n_addr,
        line_items=items2,
        e_way_bill_no=None,
        is_trap=True,
        trap_type="circular_trading",
    ))

    # Leg 3: Narmada -> Vortex (Oct 16, 08:00) - within 36 hours
    items3 = [make_line_item("7308", "Steel structures - circular leg 3", 50, 7300.0, 18)]
    items3[0]["taxable"] = cycle_amount
    items3[0]["cgst"], items3[0]["sgst"], _ = compute_tax(cycle_amount, 18)
    items3[0]["total"] = items3[0]["taxable"] + items3[0]["cgst"] + items3[0]["sgst"]
    invoices.append(Invoice(
        invoice_number="INV/25-26/902",
        invoice_date=base_date + timedelta(days=1),
        vendor_gstin=n_gstin,
        vendor_name=n_name,
        vendor_address=n_addr,
        recipient_gstin=v_gstin,
        recipient_name=v_name,
        recipient_address=v_addr,
        line_items=items3,
        e_way_bill_no=None,
        is_trap=True,
        trap_type="circular_trading",
    ))

    # Cross-billing into Deccan Precision: Vortex -> Deccan (Oct 16, 12:00)
    cross_amount = 365000.00  # Same amount
    items4 = [make_line_item("7308", "Steel structures - cross bill to Deccan", 50, 7300.0, 18)]
    items4[0]["taxable"] = cross_amount
    items4[0]["cgst"], items4[0]["sgst"], _ = compute_tax(cross_amount, 18)
    items4[0]["total"] = items4[0]["taxable"] + items4[0]["cgst"] + items4[0]["sgst"]
    invoices.append(Invoice(
        invoice_number="INV/25-26/903",
        invoice_date=base_date + timedelta(days=1),
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        recipient_gstin=DECCAN_GSTIN,
        recipient_name=DECCAN_NAME,
        recipient_address=DECCAN_ADDR,
        line_items=items4,
        e_way_bill_no=None,
        is_trap=True,
        trap_type="circular_trading",
    ))

    return invoices


# ============================================================================
# TRAP 2: HSN Rate Overcharge #1 - Medical supplies at 28% instead of 12%
# ============================================================================

def generate_hsn_overcharge_1() -> Invoice:
    """Vendor bills 28% GST instead of 12% on HSN 3004. Overcharge: ₹64,000"""
    v_gstin, v_name, v_addr = TRAP_VENDORS["medical_vendor"]

    # Taxable amount: ₹1,60,000. 28% tax = ₹44,800. 12% tax = ₹19,200. Diff = ₹25,600 per invoice.
    # Need 2 invoices to reach ₹64,000 overcharge? Let's do one with taxable ₹1,60,000 -> diff = ₹25,600
    # Actually: (28-12)% = 16% excess. ₹64,000 / 0.16 = ₹4,00,000 taxable.
    taxable = 400000.00

    items = [make_line_item("3004", "Medical/safety supplies - PPE kits", 200, 2000.0, 28)]
    items[0]["taxable"] = taxable
    items[0]["cgst"], items[0]["sgst"], _ = compute_tax(taxable, 28)
    items[0]["total"] = items[0]["taxable"] + items[0]["cgst"] + items[0]["sgst"]

    return Invoice(
        invoice_number="INV/25-26/910",
        invoice_date=date(2025, 11, 5),
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items,
        e_way_bill_no=f"EWB{random.randint(1000000000, 9999999999)}",
        is_trap=True,
        trap_type="hsn_overcharge_1",
    )


# ============================================================================
# TRAP 3: HSN Rate Overcharge #2 - Rice at 18% instead of 5%
# ============================================================================

def generate_hsn_overcharge_2() -> Invoice:
    """Vendor bills 18% GST instead of 5% on HSN 1006. Overcharge: ₹39,000"""
    v_gstin, v_name, v_addr = TRAP_VENDORS["grain_vendor"]

    # (18-5)% = 13% excess. ₹39,000 / 0.13 = ₹3,00,000 taxable.
    taxable = 300000.00

    items = [make_line_item("1006", "Bulk canteen grain - Basmati rice", 5000, 60.0, 18)]
    items[0]["taxable"] = taxable
    items[0]["cgst"], items[0]["sgst"], _ = compute_tax(taxable, 18)
    items[0]["total"] = items[0]["taxable"] + items[0]["cgst"] + items[0]["sgst"]

    return Invoice(
        invoice_number="INV/25-26/911",
        invoice_date=date(2025, 11, 12),
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items,
        e_way_bill_no=f"EWB{random.randint(1000000000, 9999999999)}",
        is_trap=True,
        trap_type="hsn_overcharge_2",
    )


# ============================================================================
# TRAP 4: Missing in GSTR-2B (Blocked ITC)
# ============================================================================

def generate_missing_gstr2b() -> list[Invoice]:
    """
    Two high-value invoices from Telangana Industrial Fasteners where tax was paid via bank,
    but vendor omitted them from GSTR-2B. Blocked ITC: ₹1,44,000
    """
    v_gstin, v_name, v_addr = TRAP_VENDORS["fasteners_vendor"]

    invoices = []

    # Invoice 1: ₹80,000 ITC (taxable ~₹4,44,444 at 18%)
    taxable1 = 444444.44
    items1 = [make_line_item("7318", "High-tensile fasteners - Grade 8.8", 10000, 44.44, 18)]
    items1[0]["taxable"] = taxable1
    items1[0]["cgst"], items1[0]["sgst"], _ = compute_tax(taxable1, 18)
    items1[0]["total"] = items1[0]["taxable"] + items1[0]["cgst"] + items1[0]["sgst"]
    invoices.append(Invoice(
        invoice_number="INV/25-26/920",
        invoice_date=date(2025, 10, 20),
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items1,
        e_way_bill_no=f"EWB{random.randint(1000000000, 9999999999)}",
        is_trap=True,
        trap_type="missing_gstr2b",
    ))

    # Invoice 2: ₹64,000 ITC (taxable ~₹3,55,555 at 18%)
    taxable2 = 355555.56
    items2 = [make_line_item("7318", "Stainless steel fasteners - SS304", 8000, 44.44, 18)]
    items2[0]["taxable"] = taxable2
    items2[0]["cgst"], items2[0]["sgst"], _ = compute_tax(taxable2, 18)
    items2[0]["total"] = items2[0]["taxable"] + items2[0]["cgst"] + items2[0]["sgst"]
    invoices.append(Invoice(
        invoice_number="INV/25-26/921",
        invoice_date=date(2025, 10, 22),
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items2,
        e_way_bill_no=f"EWB{random.randint(1000000000, 9999999999)}",
        is_trap=True,
        trap_type="missing_gstr2b",
    ))

    return invoices


# ============================================================================
# TRAP 5: Cancelled GSTIN
# ============================================================================

def generate_cancelled_gstin() -> Invoice:
    """
    Invoice dated 12 days after vendor's GSTIN became CANCELLED.
    At-risk ITC: ₹81,000
    """
    v_gstin, v_name, v_addr = TRAP_VENDORS["cancelled_vendor"]

    # GSTIN cancelled on Oct 20, 2025. Invoice dated Nov 1, 2025 (12 days after)
    # ITC at risk: ₹81,000. Taxable at 18% = ₹4,50,000
    taxable = 450000.00

    items = [make_line_item("7308", "Steel fabrication - cancelled vendor", 100, 4500.0, 18)]
    items[0]["taxable"] = taxable
    items[0]["cgst"], items[0]["sgst"], _ = compute_tax(taxable, 18)
    items[0]["total"] = items[0]["taxable"] + items[0]["cgst"] + items[0]["sgst"]

    return Invoice(
        invoice_number="INV/25-26/930",
        invoice_date=date(2025, 11, 1),  # 12 days after cancellation (Oct 20)
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items,
        e_way_bill_no=f"EWB{random.randint(1000000000, 9999999999)}",
        is_trap=True,
        trap_type="cancelled_gstin",
    )


# ============================================================================
# TRAP 6: Split-Invoice e-Way Bill Evasion
# ============================================================================

def generate_split_invoice() -> list[Invoice]:
    """
    Two invoices from same vendor on same date for ₹48,900 and ₹49,200
    Combined ₹98,100 - splitting a single consignment just under ₹50,000 threshold.
    """
    v_gstin, v_name, v_addr = TRAP_VENDORS["split_vendor"]

    invoices = []
    inv_date = date(2025, 12, 10)

    # Invoice 1: ₹48,900 total (taxable ~₹41,440 at 18%)
    taxable1 = 41440.68
    items1 = [make_line_item("8471", "Industrial controller - Part A", 2, 20720.34, 18)]
    items1[0]["taxable"] = taxable1
    items1[0]["cgst"], items1[0]["sgst"], _ = compute_tax(taxable1, 18)
    items1[0]["total"] = round(items1[0]["taxable"] + items1[0]["cgst"] + items1[0]["sgst"], 2)
    invoices.append(Invoice(
        invoice_number="INV/25-26/940",
        invoice_date=inv_date,
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items1,
        e_way_bill_no=None,  # No e-Way bill (under threshold)
        is_trap=True,
        trap_type="split_invoice",
    ))

    # Invoice 2: ₹49,200 total (taxable ~₹41,695 at 18%)
    taxable2 = 41694.92
    items2 = [make_line_item("8471", "Industrial controller - Part B", 2, 20847.46, 18)]
    items2[0]["taxable"] = taxable2
    items2[0]["cgst"], items2[0]["sgst"], _ = compute_tax(taxable2, 18)
    items2[0]["total"] = round(items2[0]["taxable"] + items2[0]["cgst"] + items2[0]["sgst"], 2)
    invoices.append(Invoice(
        invoice_number="INV/25-26/941",
        invoice_date=inv_date,
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items2,
        e_way_bill_no=None,  # No e-Way bill (under threshold)
        is_trap=True,
        trap_type="split_invoice",
    ))

    return invoices


# ============================================================================
# TRAP 7: Fuzzy Duplicate Billing
# ============================================================================

def generate_fuzzy_duplicate() -> list[Invoice]:
    """
    Two invoices (INV/25-26/089 and INV-2025-089) for ₹1,12,000
    Billed 2 days apart with slightly altered whitespace/punctuation.
    """
    v_gstin, v_name, v_addr = TRAP_VENDORS["fuzzy_vendor"]

    invoices = []
    base_taxable = 94915.25  # ~₹1,12,000 at 18%

    # Invoice 1: Normal format
    items1 = [make_line_item("8504", "Transformer 500KVA - INV/25-26/089", 1, 94915.25, 18)]
    items1[0]["taxable"] = base_taxable
    items1[0]["cgst"], items1[0]["sgst"], _ = compute_tax(base_taxable, 18)
    items1[0]["total"] = round(items1[0]["taxable"] + items1[0]["cgst"] + items1[0]["sgst"], 2)
    invoices.append(Invoice(
        invoice_number="INV/25-26/089",
        invoice_date=date(2025, 12, 20),
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items1,
        e_way_bill_no=f"EWB{random.randint(1000000000, 9999999999)}",
        is_trap=True,
        trap_type="fuzzy_duplicate",
    ))

    # Invoice 2: Fuzzy duplicate - different format, 2 days later
    items2 = [make_line_item("8504", "Transformer 500KVA - INV-2025-089", 1, 94915.25, 18)]
    items2[0]["taxable"] = base_taxable
    items2[0]["cgst"], items2[0]["sgst"], _ = compute_tax(base_taxable, 18)
    items2[0]["total"] = round(items2[0]["taxable"] + items2[0]["cgst"] + items2[0]["sgst"], 2)
    invoices.append(Invoice(
        invoice_number="INV-2025-089",
        invoice_date=date(2025, 12, 22),
        vendor_gstin=v_gstin,
        vendor_name=v_name,
        vendor_address=v_addr,
        line_items=items2,
        e_way_bill_no=f"EWB{random.randint(1000000000, 9999999999)}",
        is_trap=True,
        trap_type="fuzzy_duplicate",
    ))

    return invoices


# ============================================================================
# GSTR-2B & BANK STATEMENT GENERATION
# ============================================================================

def generate_gstr2b(invoices: list[Invoice]) -> list[dict]:
    """Generate GSTR-2B CSV rows. Excludes trap 4 (missing GSTR-2B) and trap 5 (cancelled GSTIN)."""
    rows = []
    for inv in invoices:
        if inv.trap_type in ("missing_gstr2b", "cancelled_gstin"):
            continue  # These are the traps - omitted from GSTR-2B
        for item in inv.line_items:
            rows.append({
                "gstin": inv.vendor_gstin,
                "trade_name": inv.vendor_name,
                "invoice_number": inv.invoice_number,
                "invoice_date": inv.invoice_date.strftime("%d-%m-%Y"),
                "invoice_value": round(item["total"], 2),
                "taxable_value": round(item["taxable"], 2),
                "cgst": round(item["cgst"], 2),
                "sgst": round(item["sgst"], 2),
                "igst": round(item["igst"], 2),
                "hsn_code": item["hs_code"],
                "tax_rate": item["tax_rate"],
                "place_of_supply": "36-Telangana",
            })
    return rows


def generate_bank_statement(invoices: list[Invoice]) -> list[dict]:
    """Generate bank statement CSV with payments to vendors."""
    rows = []
    txn_id = 1
    for inv in invoices:
        # Payment typically 5-15 days after invoice
        pay_date = inv.invoice_date + timedelta(days=random.randint(5, 15))
        total = sum(item["total"] for item in inv.line_items)
        rows.append({
            "txn_id": f"TXN{txn_id:06d}",
            "date": pay_date.strftime("%d-%m-%Y"),
            "description": f"NEFT/{inv.vendor_name[:20]}/{inv.invoice_number}",
            "debit": round(total, 2),
            "credit": 0,
            "balance": 0,  # Not tracking running balance
            "ref_invoice": inv.invoice_number,
            "vendor_gstin": inv.vendor_gstin,
        })
        txn_id += 1
    return rows


def generate_gstin_registry() -> dict:
    """Generate GSTIN registry with statuses including cancelled vendor."""
    registry = {}
    # Active vendors
    for gstin, name, addr in CLEAN_VENDORS:
        registry[gstin] = {"name": name, "status": "ACTIVE", "address": addr}
    for key, (gstin, name, addr) in TRAP_VENDORS.items():
        if key != "cancelled_vendor":
            registry[gstin] = {"name": name, "status": "ACTIVE", "address": addr}
    # Cancelled vendor - cancelled on Oct 20, 2025
    c_gstin, c_name, c_addr = TRAP_VENDORS["cancelled_vendor"]
    registry[c_gstin] = {
        "name": c_name,
        "status": "CANCELLED",
        "address": c_addr,
        "cancellation_date": "20-10-2025",
    }
    return registry


# ============================================================================
# MAIN GENERATION
# ============================================================================

def main():
    print("=" * 60)
    print("PRISM — Synthetic Trap Generator")
    print("=" * 60)

    # Generate clean invoices
    print("\n[1/5] Generating 35 clean baseline invoices...")
    clean_invoices = generate_clean_invoices(35)
    print(f"      Generated {len(clean_invoices)} clean invoices")

    # Generate traps
    print("\n[2/5] Planting 7 forensic traps...")
    traps = []
    traps.extend(generate_circular_trading_trap())        # Trap 1: 4 invoices
    traps.append(generate_hsn_overcharge_1())             # Trap 2: 1 invoice
    traps.append(generate_hsn_overcharge_2())             # Trap 3: 1 invoice
    traps.extend(generate_missing_gstr2b())               # Trap 4: 2 invoices
    traps.append(generate_cancelled_gstin())              # Trap 5: 1 invoice
    traps.extend(generate_split_invoice())                # Trap 6: 2 invoices
    traps.extend(generate_fuzzy_duplicate())              # Trap 7: 2 invoices
    print(f"      Planted {len(traps)} trap invoices across 7 scenarios")

    all_invoices = clean_invoices + traps

    # Render PNG invoices
    print("\n[3/5] Rendering PNG tax invoices...")
    renderer = InvoiceRenderer()
    all_bboxes = {}

    for inv in all_invoices:
        inv_dict = inv.to_dict()
        img_name = f"{inv.invoice_number.replace('/', '_').replace('-', '_')}.png"
        img_path = IMAGES_DIR / img_name
        bboxes = renderer.render(inv_dict, img_path)
        all_bboxes[inv.invoice_number] = bboxes
        # Save JSON metadata alongside image
        meta_path = IMAGES_DIR / f"{img_name}.json"
        with open(meta_path, "w") as f:
            json.dump({
                "invoice_number": inv.invoice_number,
                "invoice_date": inv.invoice_date.isoformat(),
                "vendor_gstin": inv.vendor_gstin,
                "bboxes": bboxes,
                "is_trap": inv.is_trap,
                "trap_type": inv.trap_type,
            }, f, indent=2)

    print(f"      Rendered {len(all_invoices)} invoice images to {IMAGES_DIR}")

    # Generate GSTR-2B
    print("\n[4/5] Generating GSTR-2B and Bank Statement...")
    gstr2b_rows = generate_gstr2b(all_invoices)
    gstr2b_path = GSTR2B_DIR / "gstr2b_Q3_FY25-26.csv"
    with open(gstr2b_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(gstr2b_rows[0].keys()) if gstr2b_rows else [])
        writer.writeheader()
        writer.writerows(gstr2b_rows)
    print(f"      GSTR-2B: {len(gstr2b_rows)} rows -> {gstr2b_path}")

    # Generate Bank Statement
    bank_rows = generate_bank_statement(all_invoices)
    bank_path = BANK_DIR / "bank_statement_Q3_FY25-26.csv"
    with open(bank_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(bank_rows[0].keys()) if bank_rows else [])
        writer.writeheader()
        writer.writerows(bank_rows)
    print(f"      Bank Statement: {len(bank_rows)} rows -> {bank_path}")

    # Generate GSTIN Registry
    registry = generate_gstin_registry()
    registry_path = OUTPUT_DIR / "gstin_registry.json"
    with open(registry_path, "w") as f:
        json.dump(registry, f, indent=2)
    print(f"      GSTIN Registry: {len(registry)} entries -> {registry_path}")

    # Save combined invoices JSON
    invoices_json = INVOICES_DIR / "all_invoices.json"
    with open(invoices_json, "w") as f:
        json.dump([inv.to_dict() for inv in all_invoices], f, indent=2, default=str)
    print(f"\n[5/5] Saved combined invoices -> {invoices_json}")

    # Print trap summary
    print("\n" + "=" * 60)
    print("TRAP SUMMARY (Known Ground Truth)")
    print("=" * 60)
    trap_summary = {
        "circular_trading": {"count": 0, "amount": 1460000},
        "hsn_overcharge_1": {"count": 0, "amount": 64000},
        "hsn_overcharge_2": {"count": 0, "amount": 39000},
        "missing_gstr2b": {"count": 0, "amount": 144000},
        "cancelled_gstin": {"count": 0, "amount": 81000},
        "split_invoice": {"count": 0, "amount": 98100},
        "fuzzy_duplicate": {"count": 0, "amount": 112000},
    }
    for inv in traps:
        if inv.trap_type:
            trap_summary[inv.trap_type]["count"] += 1

    for trap_type, info in trap_summary.items():
        print(f"  {trap_type:25s} | {info['count']} invoices | Rs.{info['amount']:,} discrepancy")

    total_recoverable = sum(info["amount"] for info in trap_summary.values())
    print(f"  {'TOTAL RECOVERABLE':25s} |           | Rs.{total_recoverable:,}")
    print("=" * 60)
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print("Done!")


if __name__ == "__main__":
    main()