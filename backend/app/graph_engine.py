"""
PRISM — Deterministic Forensic Graph Engine

Builds a networkx.DiGraph from invoices, GSTR-2B, bank transactions, and GSTIN registry.
Implements 3 independent forensic solvers for:
1. Circular Trading Detection
2. HSN Rate Overcharge & ITC Leakage
3. Duplicate & Split-Invoice Evasion
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import networkx as nx
from rapidfuzz import fuzz, process

from app.schemas import (
    ExtractedDocument,
    ForensicFinding,
    GraphEdge,
    GraphNode,
    GraphPayload,
    LineItem,
    SummaryKPIs,
    HSN_SLABS,
    validate_gstin_checksum,
)

# ============================================================================
# CONSTANTS & PATHS
# ============================================================================

BACKEND_DIR = Path(__file__).parent.parent
SAMPLE_DIR = BACKEND_DIR / "data" / "sample"
INVOICES_DIR = SAMPLE_DIR / "invoices"
IMAGES_DIR = SAMPLE_DIR / "images"
GSTR2B_DIR = SAMPLE_DIR / "gstr2b"
BANK_DIR = SAMPLE_DIR / "bank"
REGISTRY_PATH = SAMPLE_DIR / "gstin_registry.json"

# Detection thresholds
CIRCULAR_TIME_WINDOW_HOURS = 72
CIRCULAR_MIN_CYCLE_VALUE = 100000  # ₹1L minimum
SPLIT_INVOICE_THRESHOLD = 50000  # ₹50k e-Way bill threshold
FUZZY_DUPLICATE_THRESHOLD = 90  # Fuzz ratio for invoice number similarity
FUZZY_DATE_WINDOW_DAYS = 5  # Days window for fuzzy duplicates
MIN_RING_MARGIN = 0.02  # ring invoices must stay within 2% of each other's value


# ============================================================================
# EVIDENCE LOCATION (X-RAY BOUNDING BOXES)
# ============================================================================

_BBOX_CACHE: dict[str, dict[str, list[float]]] = {}


def document_stem(invoice_number: str) -> str:
    """Map an invoice number to its rendered-image/bbox file stem."""
    return invoice_number.replace("/", "_").replace("\\", "_").replace("-", "_")


def load_bbox_metadata(invoice_number: str) -> dict[str, list[float]]:
    """Load per-field pixel bounding boxes for a rendered invoice image."""
    key = document_stem(invoice_number)
    if key in _BBOX_CACHE:
        return _BBOX_CACHE[key]

    path = IMAGES_DIR / f"{key}.png.json"
    if not path.exists():
        _BBOX_CACHE[key] = {}
        return {}

    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)

    bboxes = data.get("bboxes", {})
    _BBOX_CACHE[key] = bboxes
    return bboxes


def bbox_for(invoice_number: str, *fields: str) -> list[float]:
    """Return the first available bounding box for the given field names."""
    bboxes = load_bbox_metadata(invoice_number)
    for field in fields:
        box = bboxes.get(field)
        if box and len(box) == 4:
            return [float(value) for value in box]
    return []


def bbox_union(invoice_number: str, *fields: str) -> list[float]:
    """Return one box covering every available field, e.g. a whole table row."""
    bboxes = load_bbox_metadata(invoice_number)
    boxes = [
        bboxes[field]
        for field in fields
        if bboxes.get(field) and len(bboxes[field]) == 4
    ]
    if not boxes:
        return []
    return [
        float(min(box[0] for box in boxes)),
        float(min(box[1] for box in boxes)),
        float(max(box[2] for box in boxes)),
        float(max(box[3] for box in boxes)),
    ]


def unique_recoverable(findings: list[ForensicFinding]) -> float:
    """
    Sum recoverable money without double-counting the same invoice.

    A single invoice can raise two findings (e.g. a cancelled GSTIN that is also
    missing from GSTR-2B). Both are real violations, but the rupee recovery is
    the same money, so the invoice contributes its largest finding once.
    """
    by_document: dict[str, float] = {}
    for finding in findings:
        key = finding.evidence_doc_id
        by_document[key] = max(by_document.get(key, 0.0), finding.recoverable_amount_inr)
    return round(sum(by_document.values()), 2)


# ============================================================================
# ENTITY RESOLUTION
# ============================================================================

class EntityResolver:
    """Resolves entities using GSTIN checksum validation + fuzzy name matching."""

    def __init__(self):
        self.gstin_to_node: dict[str, str] = {}
        self.name_to_gstin: dict[str, str] = {}
        self.node_counter = 0

    def load_registry(self, registry_path: Path) -> dict[str, dict]:
        with open(registry_path, "r") as f:
            return json.load(f)

    def resolve_gstin(self, gstin: str, registry: dict[str, dict]) -> tuple[str | None, str]:
        """Validate GSTIN checksum and resolve to canonical form."""
        if not gstin:
            return None, "unknown"
        gstin = gstin.strip().upper()
        if validate_gstin_checksum(gstin):
            return gstin, registry.get(gstin, {}).get("name", "Unknown")
        # Try fuzzy match on registry keys
        match = process.extractOne(gstin, list(registry.keys()), scorer=fuzz.ratio, score_cutoff=85)
        if match:
            matched_gstin = match[0]
            return matched_gstin, registry.get(matched_gstin, {}).get("name", "Unknown")
        return gstin, "Unknown"  # Return as-is for graph construction

    def resolve_name(self, name: str, gstin: str | None, registry: dict[str, dict]) -> str:
        """Fuzzy match vendor name to registry."""
        name_clean = re.sub(r"[^\w\s]", "", name.lower().strip())
        # Direct GSTIN lookup first
        if gstin and gstin in registry:
            return registry[gstin]["name"]
        # Fuzzy match on names
        names = {v["name"].lower(): k for k, v in registry.items()}
        match = process.extractOne(name_clean, list(names.keys()), scorer=fuzz.token_sort_ratio, score_cutoff=80)
        if match:
            return registry[names[match[0]]]["name"]
        return name

    def get_or_create_node_id(self, gstin: str | None, name: str, node_type: str) -> str:
        """Get existing node ID or create new one."""
        key = gstin or name
        if key in self.gstin_to_node:
            return self.gstin_to_node[key]
        self.node_counter += 1
        node_id = f"NODE-{self.node_counter:04d}"
        self.gstin_to_node[key] = node_id
        if gstin:
            self.name_to_gstin[gstin] = node_id
        return node_id


# ============================================================================
# DATA LOADING
# ============================================================================

def load_invoices() -> list[dict]:
    path = INVOICES_DIR / "all_invoices.json"
    with open(path, "r") as f:
        return json.load(f)


def load_gstr2b() -> list[dict]:
    path = GSTR2B_DIR / "gstr2b_Q3_FY25-26.csv"
    import csv
    rows = []
    with open(path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def load_bank() -> list[dict]:
    path = BANK_DIR / "bank_statement_Q3_FY25-26.csv"
    import csv
    rows = []
    with open(path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def load_registry() -> dict[str, dict]:
    with open(REGISTRY_PATH, "r") as f:
        return json.load(f)


def parse_date(date_str: str) -> datetime:
    """Parse various date formats."""
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return datetime.min


# ============================================================================
# GRAPH BUILDER
# ============================================================================

class ForensicGraphBuilder:
    """Builds the forensic knowledge graph from all data sources."""

    def __init__(self):
        self.graph = nx.MultiDiGraph()
        self.resolver = EntityResolver()
        self.registry = load_registry()
        self.invoice_docs: dict[str, dict] = {}  # invoice_number -> invoice dict

    def build(self) -> nx.MultiDiGraph:
        invoices = load_invoices()
        gstr2b_rows = load_gstr2b()
        bank_rows = load_bank()

        # Load all invoices into lookup
        for inv in invoices:
            self.invoice_docs[inv["invoice_number"]] = inv

        # Add Deccan Precision as central node
        deccan_id = self.resolver.get_or_create_node_id(DECCAN_GSTIN, DECCAN_NAME, "company")
        self.graph.add_node(deccan_id, gstin=DECCAN_GSTIN, name=DECCAN_NAME, node_type="company")

        # Process invoices -> add vendor nodes and invoice edges
        for inv in invoices:
            self._process_invoice(inv, deccan_id)

        # Process GSTR-2B -> add match edges
        self._process_gstr2b(gstr2b_rows)

        # Process Bank -> add payment edges
        self._process_bank(bank_rows)

        # Add GSTIN status nodes
        self._process_registry()

        return self.graph

    def _process_invoice(self, inv: dict, deccan_id: str):
        vendor_gstin = inv["vendor"]["gstin"]
        vendor_name = inv["vendor"]["name"]
        recipient_gstin = inv.get("recipient", {}).get("gstin", DECCAN_GSTIN)
        recipient_name = inv.get("recipient", {}).get("name", DECCAN_NAME)

        # Resolve vendor
        resolved_gstin, resolved_name = self.resolver.resolve_gstin(vendor_gstin, self.registry)
        vendor_node_id = self.resolver.get_or_create_node_id(resolved_gstin, resolved_name, "vendor")

        # Add vendor node
        if not self.graph.has_node(vendor_node_id):
            self.graph.add_node(vendor_node_id, gstin=resolved_gstin, name=resolved_name, node_type="vendor")

        # Resolve recipient (default is Deccan)
        if recipient_gstin == DECCAN_GSTIN:
            recipient_node_id = deccan_id
        else:
            rec_resolved_gstin, rec_resolved_name = self.resolver.resolve_gstin(recipient_gstin, self.registry)
            recipient_node_id = self.resolver.get_or_create_node_id(rec_resolved_gstin, rec_resolved_name, "vendor")
            if not self.graph.has_node(recipient_node_id):
                self.graph.add_node(recipient_node_id, gstin=rec_resolved_gstin, name=rec_resolved_name, node_type="vendor")

        # Add invoice edge: Vendor -> Recipient
        total_amount = sum(li["total"] for li in inv["line_items"])
        tax_amount = sum(li["cgst"] + li["sgst"] + li["igst"] for li in inv["line_items"])
        taxable_amount = sum(li["taxable"] for li in inv["line_items"])

        inv_date = parse_date(inv["invoice_date"])

        self.graph.add_edge(
            vendor_node_id,
            recipient_node_id,
            edge_type="invoice",
            amount_inr=total_amount,
            taxable_inr=taxable_amount,
            tax_inr=tax_amount,
            invoice_date=inv_date.isoformat() if inv_date != datetime.min else inv["invoice_date"],
            invoice_number=inv["invoice_number"],
            e_way_bill_no=inv.get("e_way_bill_no"),
            hs_codes=[li["hs_code"] for li in inv["line_items"]],
            line_items=inv["line_items"],
            is_trap=inv.get("is_trap", False),
            trap_type=inv.get("trap_type"),
        )

    def _process_gstr2b(self, rows: list[dict]):
        for row in rows:
            vendor_gstin = row["gstin"]
            inv_no = row["invoice_number"]

            # Resolve vendor
            resolved_gstin, resolved_name = self.resolver.resolve_gstin(vendor_gstin, self.registry)
            vendor_node_id = self.resolver.get_or_create_node_id(resolved_gstin, resolved_name, "vendor")

            # Find matching invoice edge and mark as GSTR-2B matched
            deccan_id = self.resolver.name_to_gstin.get(DECCAN_GSTIN) or "NODE-0001"
            for u, v, data in self.graph.edges(data=True):
                if u == vendor_node_id and v == deccan_id and data.get("invoice_number") == inv_no:
                    data["gstr2b_matched"] = True
                    data["gstr2b_taxable"] = float(row["taxable_value"])
                    data["gstr2b_cgst"] = float(row["cgst"])
                    data["gstr2b_sgst"] = float(row["sgst"])
                    data["gstr2b_igst"] = float(row["igst"])
                    break

    def _process_bank(self, rows: list[dict]):
        for row in rows:
            vendor_gstin = row.get("vendor_gstin", "")
            ref_inv = row.get("ref_invoice", "")

            if vendor_gstin:
                resolved_gstin, resolved_name = self.resolver.resolve_gstin(vendor_gstin, self.registry)
                vendor_node_id = self.resolver.get_or_create_node_id(resolved_gstin, resolved_name, "vendor")

                deccan_id = self.resolver.name_to_gstin.get(DECCAN_GSTIN) or "NODE-0001"
                if self.graph.has_node(vendor_node_id) and self.graph.has_node(deccan_id):
                    self.graph.add_edge(
                        deccan_id,
                        vendor_node_id,
                        edge_type="bank_transfer",
                        amount_inr=float(row["debit"]),
                        invoice_date=row["date"],
                        doc_id=row["txn_id"],
                        metadata={"ref_invoice": ref_inv},
                    )

    def _process_registry(self):
        for gstin, info in self.registry.items():
            if gstin == DECCAN_GSTIN:
                continue
            resolved_gstin, resolved_name = self.resolver.resolve_gstin(gstin, self.registry)
            node_id = self.resolver.get_or_create_node_id(resolved_gstin, resolved_name, "registry")
            if not self.graph.has_node(node_id):
                self.graph.add_node(node_id, gstin=resolved_gstin, name=resolved_name, node_type="registry")
            self.graph.nodes[node_id]["gstin_status"] = info.get("status", "ACTIVE")
            self.graph.nodes[node_id]["cancellation_date"] = info.get("cancellation_date")


DECCAN_GSTIN = "36AABCD4821M1ZL"
DECCAN_NAME = "Deccan Precision Components Pvt Ltd"


# ============================================================================
# FORENSIC SOLVER 1: CIRCULAR TRADING
# ============================================================================

def detect_circular_trading(graph: nx.MultiDiGraph) -> list[ForensicFinding]:
    """
    Detect circular trading rings using nx.simple_cycles.
    Criteria:
    - Directed cycle within 72 hours
    - Combined value >= ₹1L
    - Zero e-Way bills on cycle edges
    - <2% margin retention
    """
    findings = []
    finding_counter = 0

    # Find all simple cycles (max length 6 for performance)
    try:
        cycles = list(nx.simple_cycles(graph, length_bound=6))
    except Exception:
        cycles = []

    for cycle in cycles:
        if len(cycle) < 3:
            continue  # Need at least 3 entities for a ring

        # Check if cycle involves invoice edges only (MultiDiGraph: pick any invoice edge between consecutive nodes)
        cycle_edges = []
        valid_cycle = True
        for i in range(len(cycle)):
            u = cycle[i]
            v = cycle[(i + 1) % len(cycle)]
            if graph.has_edge(u, v):
                # MultiDiGraph: get_edge_data returns {key: attrs}
                all_edges = graph.get_edge_data(u, v) or {}
                invoice_edges = [d for d in all_edges.values() if d.get("edge_type") == "invoice"]
                if invoice_edges:
                    cycle_edges.append((u, v, invoice_edges[0]))
                else:
                    valid_cycle = False
                    break
            else:
                valid_cycle = False
                break

        if not valid_cycle or len(cycle_edges) < 3:
            continue

        # Check temporal window: all edges within 72 hours
        dates = [parse_date(e[2]["invoice_date"]) for e in cycle_edges]
        if max(dates) - min(dates) > timedelta(hours=CIRCULAR_TIME_WINDOW_HOURS):
            continue

        # Check zero e-Way bills
        if any(e[2].get("e_way_bill_no") for e in cycle_edges):
            continue

        # Calculate total circulating value
        total_taxable = sum(e[2].get("taxable_inr", 0) for e in cycle_edges)
        if total_taxable < CIRCULAR_MIN_CYCLE_VALUE:
            continue

        # Check margin retention (<2%): ring invoice values must be near-identical
        values = [e[2].get("taxable_inr", 0) for e in cycle_edges]
        margin = (max(values) - min(values)) / max(values) if max(values) > 0 else 0.0
        if margin > MIN_RING_MARGIN:
            continue

        finding_counter += 1
        involved_nodes = [cycle[i] for i in range(len(cycle))]
        evidence_doc = cycle_edges[0][2].get("invoice_number", "")
        total_tax = sum(e[2].get("tax_inr", 0) for e in cycle_edges)

        findings.append(ForensicFinding(
            finding_id=f"FND-CT-{finding_counter:03d}",
            severity="critical",
            category="circular_trading",
            recoverable_amount_inr=round(total_tax, 2),
            billed_tax_inr=round(total_tax, 2),
            legal_tax_inr=0.0,
            exposure_inr=round(total_taxable, 2),
            involved_node_ids=involved_nodes,
            evidence_doc_id=evidence_doc,
            evidence_bbox=bbox_for(evidence_doc, "supplier_gstin", "header_amount", "total_amount"),
            statutory_reference="CGST Act s.16, 17(5); Circular Trading provisions",
            explanation=f"Circular trading ring detected among {len(cycle)} entities. "
                       f"₹{total_taxable:,.0f} circulated within {(max(dates)-min(dates)).total_seconds()/3600:.0f} hours "
                       f"with zero e-Way bills and <2% margin retention. "
                       f"Total GST at risk: ₹{total_tax:,.0f}",
            recommended_action="Issue show-cause notice u/s 73/74. Block ITC for all entities in the ring. "
                              "Refer to DGGI for investigation of fake invoice syndicate.",
        ))

    return findings


# ============================================================================
# FORENSIC SOLVER 2: HSN RATE OVERCHARGE & ITC LEAKAGE
# ============================================================================

def detect_itc_and_hsn_leakage(graph: nx.MultiDiGraph) -> list[ForensicFinding]:
    """
    Detect:
    1. HSN rate overcharge (vendor bills higher than statutory rate)
    2. Missing GSTR-2B entries (ITC claimed but not in GSTR-2B)
    3. Cancelled GSTIN invoices (ITC at risk)
    4. Blocked ITC u/s 17(5) (e.g., passenger vehicles HSN 8703)
    """
    findings = []
    finding_counter = 0

    deccan_id = None
    for node_id, data in graph.nodes(data=True):
        if data.get("gstin") == DECCAN_GSTIN:
            deccan_id = node_id
            break

    if not deccan_id:
        return findings

    # Check all incoming invoice edges to Deccan
    for u, v, data in graph.in_edges(deccan_id, data=True):
        if data.get("edge_type") != "invoice":
            continue

        vendor_node = graph.nodes[u]
        vendor_gstin = vendor_node.get("gstin", "")
        vendor_name = vendor_node.get("name", "")
        inv_no = data.get("invoice_number", "")
        inv_date = parse_date(data.get("invoice_date", ""))

        line_items = data.get("line_items", [])

        # 1. HSN Rate Overcharge
        for idx, li in enumerate(line_items):
            hs_code = str(li.get("hs_code", "")).strip().replace(".", "").replace("-", "")
            billed_rate = li.get("tax_rate", 0)
            taxable = li.get("taxable", 0)

            # Get statutory rate
            statutory_entry = HSN_SLABS.get(hs_code)
            if not statutory_entry:
                # Try prefix match
                prefix4 = hs_code[:4]
                statutory_entry = HSN_SLABS.get(prefix4)

            if statutory_entry:
                statutory_rate = statutory_entry["rate_percent"]
                if billed_rate > statutory_rate + 1e-9:
                    excess_rate = billed_rate - statutory_rate
                    overcharge = round(taxable * excess_rate / 100.0, 2)

                    finding_counter += 1
                    billed_tax = round(taxable * billed_rate / 100.0, 2)
                    legal_tax = round(taxable * statutory_rate / 100.0, 2)
                    findings.append(ForensicFinding(
                        finding_id=f"FND-HSN-{finding_counter:03d}",
                        severity="high",
                        category="hsn_overcharge",
                        recoverable_amount_inr=overcharge,
                        billed_tax_inr=billed_tax,
                        legal_tax_inr=legal_tax,
                        exposure_inr=overcharge,
                        involved_node_ids=[u, deccan_id],
                        evidence_doc_id=inv_no,
                        evidence_bbox=bbox_union(
                            inv_no,
                            f"line_{idx}_desc",
                            f"line_{idx}_hsn",
                            f"line_{idx}_rate",
                            f"line_{idx}_taxpct",
                            f"line_{idx}_amount",
                        ),
                        statutory_reference=f"CGST Act s.12; HSN {hs_code} statutory rate {statutory_rate}% (Notification No. 1/2017-CT)",
                        explanation=f"Vendor {vendor_name} ({vendor_gstin}) billed GST at {billed_rate}% "
                                   f"on HSN {hs_code} ({statutory_entry['description']}), "
                                   f"but statutory rate is {statutory_rate}%. "
                                   f"Overcharged tax: ₹{overcharge:,.2f} on taxable ₹{taxable:,.2f}.",
                        recommended_action="Issue debit note to vendor for excess tax recovery. "
                                          "Adjust ITC in GSTR-3B. Penalty u/s 73/74 if intentional.",
                    ))

        # 2. Missing GSTR-2B (ITC claimed but not in GSTR-2B)
        if not data.get("gstr2b_matched", False) and data.get("tax_inr", 0) > 10000:
            finding_counter += 1
            tax_inr = round(data.get("tax_inr", 0), 2)
            findings.append(ForensicFinding(
                finding_id=f"FND-MIS-{finding_counter:03d}",
                severity="high",
                category="blocked_itc_missing_gstr2b",
                recoverable_amount_inr=tax_inr,
                billed_tax_inr=tax_inr,
                legal_tax_inr=tax_inr,
                exposure_inr=tax_inr,
                involved_node_ids=[u, deccan_id],
                evidence_doc_id=inv_no,
                evidence_bbox=bbox_for(inv_no, "total_amount", "header_amount", "header_taxpct"),
                statutory_reference="CGST Act s.16(2)(aa); Rule 36(4) - ITC restriction for non-uploaded invoices",
                explanation=f"Invoice {inv_no} from {vendor_name} ({vendor_gstin}) "
                           f"has tax of ₹{data.get('tax_inr', 0):,.2f} paid via bank transfer, "
                           f"but vendor did not report it in GSTR-2B. ITC claim blocked.",
                recommended_action="Follow up with vendor for GSTR-1 filing. "
                                  "If vendor defaults, reverse ITC in GSTR-3B. "
                                  "Consider s.73/74 proceedings against vendor.",
            ))

        # 3. Cancelled GSTIN
        gstin_status = vendor_node.get("gstin_status", "ACTIVE")
        cancellation_date_str = vendor_node.get("cancellation_date")
        if gstin_status == "CANCELLED" and cancellation_date_str:
            cancel_date = parse_date(cancellation_date_str)
            if inv_date >= cancel_date:  # Invoice on or after cancellation
                days_after = (inv_date - cancel_date).days
                finding_counter += 1
                tax_inr = round(data.get("tax_inr", 0), 2)
                findings.append(ForensicFinding(
                    finding_id=f"FND-CAN-{finding_counter:03d}",
                    severity="critical",
                    category="cancelled_gstin",
                    recoverable_amount_inr=tax_inr,
                    billed_tax_inr=tax_inr,
                    legal_tax_inr=tax_inr,
                    exposure_inr=tax_inr,
                    involved_node_ids=[u, deccan_id],
                    evidence_doc_id=inv_no,
                    evidence_bbox=bbox_for(inv_no, "supplier_gstin", "vendor_gstin", "header_amount"),
                    statutory_reference="CGST Act s.16(1) - ITC only on valid GSTIN; s.29 - Cancellation",
                    explanation=f"Invoice {inv_no} dated {inv_date.strftime('%d-%m-%Y')} from "
                               f"{vendor_name} ({vendor_gstin}) whose GSTIN was cancelled on "
                               f"{cancel_date.strftime('%d-%m-%Y')} ({days_after} days prior). "
                               f"ITC of ₹{data.get('tax_inr', 0):,.2f} at risk.",
                    recommended_action="Immediately reverse ITC claimed on this invoice. "
                                      "Issue notice to vendor. Report to GSTN.",
                ))

        # 4. Blocked ITC u/s 17(5) - Passenger vehicles (HSN 8703)
        for idx, li in enumerate(line_items):
            hs_code = str(li.get("hs_code", "")).strip().replace(".", "").replace("-", "")
            statutory_entry = HSN_SLABS.get(hs_code)
            if not statutory_entry:
                prefix4 = hs_code[:4]
                statutory_entry = HSN_SLABS.get(prefix4)
            if statutory_entry and statutory_entry.get("blocked_u/s_17_5"):
                finding_counter += 1
                line_tax = round(li.get("cgst", 0) + li.get("sgst", 0) + li.get("igst", 0), 2)
                findings.append(ForensicFinding(
                    finding_id=f"FND-BLK-{finding_counter:03d}",
                    severity="medium",
                    category="blocked_itc_missing_gstr2b",
                    recoverable_amount_inr=line_tax,
                    billed_tax_inr=line_tax,
                    legal_tax_inr=line_tax,
                    exposure_inr=line_tax,
                    involved_node_ids=[u, deccan_id],
                    evidence_doc_id=inv_no,
                    evidence_bbox=bbox_union(
                        inv_no,
                        f"line_{idx}_desc",
                        f"line_{idx}_hsn",
                        f"line_{idx}_amount",
                    ),
                    statutory_reference="CGST Act s.17(5)(a) - Blocked ITC for motor vehicles (HSN 8703)",
                    explanation=f"Invoice {inv_no} contains HSN {hs_code} ({statutory_entry['description']}) "
                               f"which has ITC blocked u/s 17(5). Tax of ₹{li.get('cgst',0)+li.get('sgst',0)+li.get('igst',0):,.2f} "
                               f"ineligible for ITC.",
                    recommended_action="Reverse ITC in GSTR-3B. Ensure blocked ITC not claimed.",
                ))

    return findings


# ============================================================================
# FORENSIC SOLVER 3: DUPLICATES & SPLIT INVOICES
# ============================================================================

def detect_duplicates_and_splits(graph: nx.MultiDiGraph) -> list[ForensicFinding]:
    """
    Detect:
    1. Fuzzy duplicate invoices (similar number, same vendor, same amount, close dates)
    2. Split-invoice e-Way bill evasion (same vendor, same date, combined > ₹50k, each < ₹50k)
    """
    findings = []
    finding_counter = 0

    deccan_id = None
    for node_id, data in graph.nodes(data=True):
        if data.get("gstin") == DECCAN_GSTIN:
            deccan_id = node_id
            break

    if not deccan_id:
        return findings

    # Collect all invoice edges to Deccan
    invoices = []
    for u, v, data in graph.in_edges(deccan_id, data=True):
        if data.get("edge_type") == "invoice":
            invoices.append({
                "vendor_node": u,
                "vendor_gstin": graph.nodes[u].get("gstin", ""),
                "vendor_name": graph.nodes[u].get("name", ""),
                "invoice_number": data.get("invoice_number", ""),
                "invoice_date": parse_date(data.get("invoice_date", "")),
                "taxable": data.get("taxable_inr", 0),
                "tax": data.get("tax_inr", 0),
                "total": data.get("amount_inr", 0),
                "e_way_bill": data.get("e_way_bill_no"),
                "line_items": data.get("line_items", []),
                "edge_data": data,
            })

    # 1. Fuzzy Duplicate Detection
    for i in range(len(invoices)):
        for j in range(i + 1, len(invoices)):
            inv1, inv2 = invoices[i], invoices[j]

            # Same vendor
            if inv1["vendor_gstin"] != inv2["vendor_gstin"]:
                continue

            # Duplicate invoice numbers: must share the same trailing number
            # (high fuzz ratio alone flags sequential numbers like 940/941)
            def trailing_num(s: str) -> str:
                m = re.search(r"(\d+)$", s)
                return m.group(1) if m else ""

            t1, t2 = trailing_num(inv1["invoice_number"]), trailing_num(inv2["invoice_number"])
            if not t1 or t1 != t2:
                continue

            # Same or very close amounts
            amt_diff = abs(inv1["total"] - inv2["total"])
            if amt_diff > max(inv1["total"], inv2["total"]) * 0.02:  # >2% difference
                continue

            # Close dates
            date_diff = abs((inv1["invoice_date"] - inv2["invoice_date"]).days)
            if date_diff > FUZZY_DATE_WINDOW_DAYS:
                continue

            # Found fuzzy duplicate
            finding_counter += 1
            findings.append(ForensicFinding(
                finding_id=f"FND-DUP-{finding_counter:03d}",
                severity="high",
                category="fuzzy_duplicate",
                recoverable_amount_inr=round(inv2["tax"], 2),  # Second invoice's tax is duplicate
                billed_tax_inr=round(inv2["tax"], 2),
                legal_tax_inr=0.0,
                exposure_inr=round(inv2["tax"], 2),
                involved_node_ids=[inv1["vendor_node"], deccan_id],
                evidence_doc_id=inv2["invoice_number"],
                evidence_bbox=bbox_for(inv2["invoice_number"], "total_amount", "header_amount", "header_num"),
                statutory_reference="CGST Act s.16 - Duplicate ITC claim; s.73/74 - Penalty for fraud",
                explanation=f"Fuzzy duplicate invoices detected: '{inv1['invoice_number']}' "
                           f"({inv1['invoice_date'].strftime('%d-%m-%Y')}) and "
                           f"'{inv2['invoice_number']}' ({inv2['invoice_date'].strftime('%d-%m-%Y')}) "
                           f"from {inv1['vendor_name']} ({inv1['vendor_gstin']}). "
                           f"Invoice numbers share trailing id '{t1}', amounts ₹{inv1['total']:,.2f} vs ₹{inv2['total']:,.2f}, "
                           f"{date_diff} days apart. Duplicate ITC: ₹{inv2['tax']:,.2f}.",
                recommended_action="Reverse ITC on duplicate invoice. Issue show-cause notice to vendor. "
                                  "Penalty u/s 73/74 for fraudulent duplicate billing.",
            ))

    # 2. Split Invoice Detection (e-Way bill evasion)
    # Group by vendor + date
    vendor_date_groups = defaultdict(list)
    for inv in invoices:
        key = (inv["vendor_gstin"], inv["invoice_date"].date())
        vendor_date_groups[key].append(inv)

    for (vendor_gstin, inv_date), group in vendor_date_groups.items():
        if len(group) < 2:
            continue

        # Check if all invoices in group are under ₹50k but combined > ₹50k
        individual_totals = [g["total"] for g in group]
        combined_total = sum(individual_totals)
        all_under_threshold = all(t < SPLIT_INVOICE_THRESHOLD for t in individual_totals)

        if all_under_threshold and combined_total > SPLIT_INVOICE_THRESHOLD:
            # Check if they're for similar items (same HSN codes)
            all_hsns = set()
            for g in group:
                for li in g["line_items"]:
                    all_hsns.add(li.get("hs_code", ""))
            # If same HSN, likely split consignment

            finding_counter += 1
            vendor_name = group[0]["vendor_name"]
            inv_nums = ", ".join(g["invoice_number"] for g in group)
            total_tax = sum(g["tax"] for g in group)

            findings.append(ForensicFinding(
                finding_id=f"FND-SPL-{finding_counter:03d}",
                severity="high",
                category="split_invoice_evasion",
                recoverable_amount_inr=0.0,  # Not a tax recovery, but compliance violation
                billed_tax_inr=round(total_tax, 2),
                legal_tax_inr=round(total_tax, 2),
                exposure_inr=round(combined_total, 2),
                involved_node_ids=[group[0]["vendor_node"], deccan_id],
                evidence_doc_id=group[0]["invoice_number"],
                evidence_bbox=bbox_for(group[0]["invoice_number"], "total_amount", "header_amount", "header_num"),
                statutory_reference="CGST Rule 138 - e-Way bill mandatory for consignment > ₹50,000",
                explanation=f"Split invoice e-Way bill evasion: {len(group)} invoices on "
                           f"{inv_date.strftime('%d-%m-%Y')} from {vendor_name} ({vendor_gstin}) "
                           f"({inv_nums}) each under ₹50,000 threshold "
                           f"(individual: {', '.join(f'₹{t:,.0f}' for t in individual_totals)}), "
                           f"but combined value ₹{combined_total:,.0f} exceeds mandatory e-Way bill threshold. "
                           f"No e-Way bills generated.",
                recommended_action="Penalty u/s 129 for e-Way bill violation. "
                                  "Investigate if single consignment was split. "
                                  "Issue notice to vendor and transporter.",
            ))

    return findings


# ============================================================================
# MAIN ENGINE
# ============================================================================

class ForensicEngine:
    """Main forensic analysis engine."""

    def __init__(self):
        self.builder = ForensicGraphBuilder()
        self.graph: nx.MultiDiGraph | None = None
        self.findings: list[ForensicFinding] = []

    def run(self) -> GraphPayload:
        """Run full forensic analysis and return GraphPayload."""
        print("Building forensic graph...")
        self.graph = self.builder.build()
        print(f"Graph built: {self.graph.number_of_nodes()} nodes, {self.graph.number_of_edges()} edges")

        print("Running forensic solvers...")
        all_findings = []

        # Solver 1: Circular Trading
        print("  [1/3] Detecting circular trading...")
        ct_findings = detect_circular_trading(self.graph)
        all_findings.extend(ct_findings)
        print(f"      Found {len(ct_findings)} circular trading findings")

        # Solver 2: HSN/ITC Leakage
        print("  [2/3] Detecting HSN overcharge & ITC leakage...")
        hs_findings = detect_itc_and_hsn_leakage(self.graph)
        all_findings.extend(hs_findings)
        print(f"      Found {len(hs_findings)} HSN/ITC findings")

        # Solver 3: Duplicates & Splits
        print("  [3/3] Detecting duplicates & split invoices...")
        ds_findings = detect_duplicates_and_splits(self.graph)
        all_findings.extend(ds_findings)
        print(f"      Found {len(ds_findings)} duplicate/split findings")

        self.findings = all_findings
        print(f"\nTotal findings: {len(all_findings)}")

        # Build payload
        return self._build_payload()

    def _build_payload(self) -> GraphPayload:
        nodes = []
        for node_id, data in self.graph.nodes(data=True):
            nodes.append(GraphNode(
                node_id=node_id,
                gstin=data.get("gstin"),
                name=data.get("name", node_id),
                node_type=data.get("node_type", "unknown"),
                metadata={k: v for k, v in data.items() if k not in ("gstin", "name", "node_type")},
            ))

        edges = []
        for u, v, data in self.graph.edges(data=True):
            edges.append(GraphEdge(
                source=u,
                target=v,
                edge_type=data.get("edge_type", "unknown"),
                amount_inr=data.get("amount_inr", 0),
                invoice_date=data.get("invoice_date"),
                doc_id=data.get("invoice_number") or data.get("doc_id"),
                metadata={k: v for k, v in data.items()
                         if k not in ("edge_type", "amount_inr", "invoice_date", "invoice_number", "doc_id")},
            ))

        # Summary KPIs
        total_invoices = sum(1 for _, _, d in self.graph.edges(data=True) if d.get("edge_type") == "invoice")
        total_vendors = sum(1 for _, d in self.graph.nodes(data=True) if d.get("node_type") == "vendor")
        total_taxable = sum(d.get("taxable_inr", 0) for _, _, d in self.graph.edges(data=True) if d.get("edge_type") == "invoice")
        total_tax = sum(d.get("tax_inr", 0) for _, _, d in self.graph.edges(data=True) if d.get("edge_type") == "invoice")

        blocked_findings = [
            f for f in self.findings
            if f.category in ("blocked_itc_missing_gstr2b", "cancelled_gstin")
        ]
        circular_exposure = round(
            sum(f.exposure_inr for f in self.findings if f.category == "circular_trading"), 2
        )

        summary = SummaryKPIs(
            total_invoices=total_invoices,
            total_vendors=total_vendors,
            total_taxable_inr=round(total_taxable, 2),
            total_tax_inr=round(total_tax, 2),
            findings_count=len(self.findings),
            # Net of invoices that raise more than one finding for the same money.
            total_recoverable_inr=unique_recoverable(self.findings),
            circular_exposure_inr=circular_exposure,
            blocked_itc_inr=unique_recoverable(blocked_findings),
            critical_findings=sum(1 for f in self.findings if f.severity == "critical"),
            high_findings=sum(1 for f in self.findings if f.severity == "high"),
        )

        return GraphPayload(
            nodes=nodes,
            edges=edges,
            findings=self.findings,
            summary_kpis=summary,
        )


def run_forensic_analysis() -> GraphPayload:
    """Convenience function to run full analysis."""
    engine = ForensicEngine()
    return engine.run()


if __name__ == "__main__":
    payload = run_forensic_analysis()
    print("\n" + "=" * 60)
    print("FORENSIC ANALYSIS COMPLETE")
    print("=" * 60)
    print(f"Nodes: {len(payload.nodes)}")
    print(f"Edges: {len(payload.edges)}")
    print(f"Findings: {payload.summary_kpis.findings_count}")
    print(f"Total Recoverable: ₹{payload.summary_kpis.total_recoverable_inr:,.2f}")
    print(f"Critical: {payload.summary_kpis.critical_findings}, High: {payload.summary_kpis.high_findings}")
    print("\nFindings:")
    for f in payload.findings:
        print(f"  {f.finding_id} | {f.severity:8s} | {f.category:30s} | ₹{f.recoverable_amount_inr:>12,.2f} | {f.explanation[:80]}...")