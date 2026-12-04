"""
PRISM — Pydantic v2 Data Models for Financial Forensic Engine
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


HSN_SLABS_PATH = Path(__file__).parent.parent / "data" / "hsn_slabs.json"


def load_hsn_slabs() -> dict[str, dict[str, Any]]:
    """Load HSN code -> rate mapping from JSON."""
    with open(HSN_SLABS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    slab_map: dict[str, dict[str, Any]] = {}
    for entry in data.get("HSN_CODES", []):
        code = str(entry["code"])
        if "subcode" in entry:
            code = str(entry["subcode"])
        slab_map[code] = {
            "rate_percent": entry["rate_percent"],
            "description": entry["description"],
            "blocked_u/s_17_5": entry.get("blocked_u/s_17_5", False),
        }
    return slab_map


HSN_SLABS = load_hsn_slabs()


GSTIN_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def validate_gstin_checksum(gstin: str) -> bool:
    """Validate 15-character Indian GSTIN checksum (ISO-7064 MOD 37-36 with digit folding)."""
    if len(gstin) != 15:
        return False
    if not re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[0-9A-Z]{1}[Z]{1}[0-9A-Z]{1}$", gstin):
        return False
    s, factor = 0, 1
    for ch in gstin[:14]:
        d = factor * GSTIN_CHARSET.index(ch)
        s += d // 36 + d % 36
        factor = 2 if factor == 1 else 1
    return GSTIN_CHARSET[(36 - s % 36) % 36] == gstin[14]


def compute_gstin_checksum(base_14: str) -> str:
    """Compute the checksum character for a 14-character GSTIN base."""
    if len(base_14) != 14:
        raise ValueError("Base must be 14 characters")
    s, factor = 0, 1
    for ch in base_14:
        d = factor * GSTIN_CHARSET.index(ch)
        s += d // 36 + d % 36
        factor = 2 if factor == 1 else 1
    return GSTIN_CHARSET[(36 - s % 36) % 36]


class LineItem(BaseModel):
    """Single line item on an invoice."""
    hs_code: str = Field(..., description="HSN/SAC code (4-8 digits)")
    description: str = Field(..., description="Item description")
    quantity: float = Field(..., gt=0)
    unit_price: float = Field(..., ge=0)
    tax_rate_percent: float = Field(..., ge=0, le=28)
    taxable_amount: float = Field(..., ge=0)
    cgst_amount: float = Field(..., ge=0)
    sgst_amount: float = Field(..., ge=0)
    igst_amount: float = Field(..., ge=0)
    total_amount: float = Field(..., ge=0)
    bbox: list[float] = Field(default_factory=list, description="Pixel coordinates [x1, y1, x2, y2]")

    @field_validator("hs_code", mode="before")
    @classmethod
    def normalize_hs_code(cls, v: str) -> str:
        return str(v).strip().replace(".", "").replace("-", "")

    def statutory_rate(self) -> float | None:
        """Get statutory GST rate for this HSN code."""
        entry = HSN_SLABS.get(self.hs_code)
        if entry:
            return entry["rate_percent"]
        # Try prefix match for 4-digit HSN
        prefix4 = self.hs_code[:4]
        entry = HSN_SLABS.get(prefix4)
        if entry:
            return entry["rate_percent"]
        return None

    def is_overcharged(self) -> bool:
        """Check if tax rate exceeds statutory rate."""
        statutory = self.statutory_rate()
        if statutory is None:
            return False
        return self.tax_rate_percent > statutory + 1e-9  # floating point tolerance

    def is_blocked_itc(self) -> bool:
        """Check if ITC is blocked u/s 17(5)."""
        entry = HSN_SLABS.get(self.hs_code)
        if entry:
            return entry.get("blocked_u/s_17_5", False)
        prefix4 = self.hs_code[:4]
        entry = HSN_SLABS.get(prefix4)
        if entry:
            return entry.get("blocked_u/s_17_5", False)
        return False

    def overcharge_amount(self) -> float:
        """Calculate overcharged tax amount in INR."""
        statutory = self.statutory_rate()
        if statutory is None or self.tax_rate_percent <= statutory:
            return 0.0
        excess_rate = self.tax_rate_percent - statutory
        return round(self.taxable_amount * excess_rate / 100.0, 2)


class ExtractedDocument(BaseModel):
    """Uploaded invoice/document data."""
    doc_id: str = Field(..., description="Unique document identifier")
    doc_type: Literal["invoice", "gstr2b", "bank_statement", "gstin_registry"] = "invoice"
    source_file: str = Field(..., description="Original filename")
    supplier_gstin: str = Field(..., description="Supplier GSTIN")
    supplier_name: str = Field(..., description="Supplier trade name")
    recipient_gstin: str = Field(..., description="Recipient GSTIN (Deccan Precision)")
    invoice_number: str | None = None
    invoice_date: str | None = None
    e_way_bill_no: str | None = None
    line_items: list[LineItem] = Field(default_factory=list)
    total_taxable: float = Field(default=0, ge=0)
    total_cgst: float = Field(default=0, ge=0)
    total_sgst: float = Field(default=0, ge=0)
    total_igst: float = Field(default=0, ge=0)
    total_amount: float = Field(default=0, ge=0)
    raw_text: str = Field(default="", description="Full OCR text")
    bbox_metadata: dict[str, list[float]] = Field(default_factory=dict, description="Entity -> bbox mapping")

    @model_validator(mode="after")
    def compute_totals(self) -> "ExtractedDocument":
        if self.line_items:
            self.total_taxable = round(sum(li.taxable_amount for li in self.line_items), 2)
            self.total_cgst = round(sum(li.cgst_amount for li in self.line_items), 2)
            self.total_sgst = round(sum(li.sgst_amount for li in self.line_items), 2)
            self.total_igst = round(sum(li.igst_amount for li in self.line_items), 2)
            self.total_amount = round(sum(li.total_amount for li in self.line_items), 2)
        return self


class ForensicFinding(BaseModel):
    """A single forensic finding with recovery details."""
    finding_id: str = Field(..., description="Unique finding identifier")
    severity: Literal["critical", "high", "medium", "low"] = "medium"
    category: Literal[
        "circular_trading",
        "hsn_overcharge",
        "blocked_itc_missing_gstr2b",
        "cancelled_gstin",
        "split_invoice_evasion",
        "fuzzy_duplicate",
    ]
    recoverable_amount_inr: float = Field(..., ge=0, description="Exact rupee recovery amount")
    billed_tax_inr: float = Field(default=0, ge=0, description="Tax the vendor charged")
    legal_tax_inr: float = Field(default=0, ge=0, description="Tax legally due under the statutory rate")
    exposure_inr: float = Field(default=0, ge=0, description="Money exposed (e.g. value circulating in a ring)")
    involved_node_ids: list[str] = Field(..., description="Entity nodes in the graph")
    evidence_doc_id: str = Field(..., description="Source document ID")
    evidence_bbox: list[float] = Field(default_factory=list, description="Pixel coordinates for UI highlight")
    statutory_reference: str = Field(..., description="GST section/rule reference")
    explanation: str = Field(..., description="Human-readable explanation")
    recommended_action: str = Field(..., description="Action to recover ITC or penalize")

    @field_validator("finding_id", mode="before")
    @classmethod
    def ensure_finding_id(cls, v: str) -> str:
        if not v.startswith("FND-"):
            return f"FND-{v}"
        return v


class GraphNode(BaseModel):
    """Node in the forensic graph."""
    node_id: str
    gstin: str | None = None
    name: str
    node_type: Literal["company", "vendor", "customer", "bank", "registry"]
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    """Edge in the forensic graph."""
    source: str
    target: str
    edge_type: Literal["invoice", "gstr2b_match", "bank_transfer", "gstin_status"]
    amount_inr: float = 0
    invoice_date: str | None = None
    doc_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SummaryKPIs(BaseModel):
    """Summary KPIs for the forensic report."""
    total_invoices: int = 0
    total_vendors: int = 0
    total_taxable_inr: float = 0
    total_tax_inr: float = 0
    findings_count: int = 0
    total_recoverable_inr: float = 0
    circular_exposure_inr: float = 0
    blocked_itc_inr: float = 0
    critical_findings: int = 0
    high_findings: int = 0


class GraphPayload(BaseModel):
    """Complete forensic graph payload for frontend."""
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    findings: list[ForensicFinding] = Field(default_factory=list)
    summary_kpis: SummaryKPIs = Field(default_factory=SummaryKPIs)
    dataset_label: str = Field(default="Demo case", description="Human-readable label for the loaded dataset")
    is_demo: bool = Field(default=True, description="True when the built-in synthetic dataset is loaded")


# Exports
__all__ = [
    "LineItem",
    "ExtractedDocument",
    "ForensicFinding",
    "GraphNode",
    "GraphEdge",
    "SummaryKPIs",
    "GraphPayload",
    "validate_gstin_checksum",
    "HSN_SLABS",
]