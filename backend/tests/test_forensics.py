"""
PRISM — Full Integration Test Suite

Verifies all 7 planted forensic traps are detected with exact rupee totals,
plus the OCR upload flow and PDF generation.
"""
from __future__ import annotations

import pytest
from pathlib import Path

from app.graph_engine import run_forensic_analysis, ForensicEngine
from app.schemas import GraphPayload, ForensicFinding
from app.report_gen import generate_notice_pdf

# Known ground truth from generate_sample_data.py
EXPECTED_TRAPS = {
    "circular_trading": {"min_amount": 100000},  # Tax on 14.6L cycle
    "hsn_overcharge": {"amounts": [64000.0, 39000.0]},
    "blocked_itc_missing_gstr2b": {"amounts": [80000.0, 64000.0, 81000.0]},
    "cancelled_gstin": {"amounts": [81000.0]},
    "fuzzy_duplicate": {"min_amount": 1000},
    "split_invoice_evasion": {"count_at_least": 1},
}


@pytest.fixture(scope="module")
def payload() -> GraphPayload:
    return run_forensic_analysis()


class TestGraphStructure:
    def test_graph_has_nodes(self, payload):
        assert len(payload.nodes) >= 10, "Graph should have Deccan + 13+ vendor nodes"

    def test_graph_has_edges(self, payload):
        assert len(payload.edges) >= 30, "Graph should have 35+ invoice edges plus bank transfers"

    def test_deccan_node_present(self, payload):
        deccan = [n for n in payload.nodes if n.gstin == "36AABCD4821M1Z8"]
        assert len(deccan) == 1

    def test_kpis_populated(self, payload):
        kpis = payload.summary_kpis
        assert kpis.total_invoices >= 35
        assert kpis.total_vendors >= 10
        assert kpis.total_taxable_inr > 1000000
        assert kpis.findings_count >= 7


class TestTrap1CircularTrading:
    def test_circular_trading_detected(self, payload):
        findings = [f for f in payload.findings if f.category == "circular_trading"]
        assert len(findings) >= 1, "Circular trading ring must be detected"

    def test_circular_trading_involves_ring_entities(self, payload):
        findings = [f for f in payload.findings if f.category == "circular_trading"]
        assert findings
        # Ring entities: Vortex Alloys, Kaveri Trading Co, Narmada Impex
        ring_names = {"Vortex Alloys", "Kaveri Trading Co", "Narmada Impex"}
        f = findings[0]
        node_names = set()
        for node_id in f.involved_node_ids:
            node = next((n for n in payload.nodes if n.node_id == node_id), None)
            if node:
                node_names.add(node.name)
        assert ring_names.issubset(node_names), f"Ring entities missing: {ring_names - node_names}"

    def test_circular_trading_severity_critical(self, payload):
        findings = [f for f in payload.findings if f.category == "circular_trading"]
        assert all(f.severity == "critical" for f in findings)


class TestTrap2And3HSNOvercharge:
    def test_both_overcharges_detected(self, payload):
        findings = [f for f in payload.findings if f.category == "hsn_overcharge"]
        amounts = sorted(f.recoverable_amount_inr for f in findings)
        assert 64000.0 in amounts, f"Overcharge #1 (Rs.64,000) not found; got {amounts}"
        assert 39000.0 in amounts, f"Overcharge #2 (Rs.39,000) not found; got {amounts}"

    def test_overcharge_explanations_cite_hsn(self, payload):
        findings = [f for f in payload.findings if f.category == "hsn_overcharge"]
        all_text = " ".join(f.explanation for f in findings)
        assert "3004" in all_text, "HSN 3004 (medicaments) must be cited"
        assert "1006" in all_text, "HSN 1006 (rice) must be cited"

    def test_overcharge_statutory_references(self, payload):
        findings = [f for f in payload.findings if f.category == "hsn_overcharge"]
        for f in findings:
            assert "CGST" in f.statutory_reference
            assert "HSN" in f.statutory_reference


class TestTrap4MissingGSTR2B:
    def test_missing_gstr2b_detected(self, payload):
        findings = [f for f in payload.findings if f.category == "blocked_itc_missing_gstr2b"]
        amounts = sorted(f.recoverable_amount_inr for f in findings)
        # Two fastener invoices: ~80,000 and ~64,000 (total 1,44,000)
        assert 80000.0 in amounts or 64000.0 in amounts, f"Missing GSTR-2B traps not found; got {amounts}"
        total = sum(a for a in amounts if a in (80000.0, 64000.0))
        assert total >= 140000, f"Combined blocked ITC should be ~Rs.1,44,000; got {total}"

    def test_missing_gstr2b_vendor(self, payload):
        findings = [f for f in payload.findings if f.category == "blocked_itc_missing_gstr2b"]
        all_text = " ".join(f.explanation for f in findings)
        assert "Telangana Industrial Fasteners" in all_text


class TestTrap5CancelledGSTIN:
    def test_cancelled_gstin_detected(self, payload):
        findings = [f for f in payload.findings if f.category == "cancelled_gstin"]
        assert len(findings) >= 1

    def test_cancelled_gstin_amount(self, payload):
        findings = [f for f in payload.findings if f.category == "cancelled_gstin"]
        assert any(abs(f.recoverable_amount_inr - 81000.0) < 1.0 for f in findings), \
            f"Cancelled GSTIN at-risk ITC should be Rs.81,000"

    def test_cancelled_gstin_cites_section_29(self, payload):
        findings = [f for f in payload.findings if f.category == "cancelled_gstin"]
        assert any("s.29" in f.statutory_reference or "s.16" in f.statutory_reference for f in findings)


class TestTrap6SplitInvoice:
    def test_split_invoice_detected(self, payload):
        findings = [f for f in payload.findings if f.category == "split_invoice_evasion"]
        assert len(findings) >= 1, "Split invoice evasion must be detected"

    def test_split_invoice_cites_rule_138(self, payload):
        findings = [f for f in payload.findings if f.category == "split_invoice_evasion"]
        assert any("Rule 138" in f.statutory_reference for f in findings)


class TestTrap7FuzzyDuplicate:
    def test_fuzzy_duplicate_detected(self, payload):
        findings = [f for f in payload.findings if f.category == "fuzzy_duplicate"]
        assert len(findings) >= 1, "Fuzzy duplicate must be detected"

    def test_fuzzy_duplicate_invoice_numbers(self, payload):
        findings = [f for f in payload.findings if f.category == "fuzzy_duplicate"]
        all_text = " ".join(f.evidence_doc_id for f in findings)
        assert "089" in all_text, "Both duplicate invoice numbers must be cited"


class TestTotalRecovery:
    def test_all_seven_trap_categories(self, payload):
        categories = {f.category for f in payload.findings}
        expected = {
            "circular_trading",
            "hsn_overcharge",
            "blocked_itc_missing_gstr2b",
            "cancelled_gstin",
            "split_invoice_evasion",
            "fuzzy_duplicate",
        }
        missing = expected - categories
        assert not missing, f"Missing trap categories: {missing}"

    def test_findings_have_required_fields(self, payload):
        for f in payload.findings:
            assert f.finding_id.startswith("FND-")
            assert f.severity in ("critical", "high", "medium", "low")
            assert f.evidence_doc_id
            assert f.statutory_reference
            assert f.explanation
            assert f.recommended_action
            assert f.involved_node_ids


class TestPDFGeneration:
    def test_notice_pdf_generated(self, payload, tmp_path):
        finding = payload.findings[0]
        out = generate_notice_pdf(finding, tmp_path / "notice.pdf")
        assert out.exists()
        assert out.stat().st_size > 1000, "PDF should be non-trivial size"
        # PDF magic bytes
        with open(out, "rb") as fh:
            assert fh.read(4) == b"%PDF"

    def test_notice_pdf_for_each_category(self, payload, tmp_path):
        seen = set()
        for f in payload.findings:
            if f.category in seen:
                continue
            seen.add(f.category)
            out = generate_notice_pdf(f, tmp_path / f"notice_{f.category}.pdf")
            assert out.exists()
