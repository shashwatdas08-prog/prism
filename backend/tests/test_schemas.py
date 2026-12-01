"""Tests for Pydantic models and schemas."""
import pytest
from app.schemas import (
    LineItem,
    ExtractedDocument,
    ForensicFinding,
    GraphNode,
    GraphEdge,
    SummaryKPIs,
    GraphPayload,
    validate_gstin_checksum,
    compute_gstin_checksum,
    HSN_SLABS,
)


class TestGSTINValidation:
    def test_valid_gstin(self):
        assert validate_gstin_checksum("36AABCD4821M1ZL") is True

    def test_known_real_gstin(self):
        # Public, well-formed GSTIN (ISO-7064 MOD 37-36 checksum)
        assert validate_gstin_checksum("27AAPFU0939F1ZV") is True

    def test_invalid_gstin(self):
        assert validate_gstin_checksum("36AABCD4821M1Z8") is False

    def test_compute_checksum(self):
        assert compute_gstin_checksum("36AABCD4821M1Z") == "L"

    def test_invalid_length(self):
        assert validate_gstin_checksum("36AABCD4821M1Z") is False
        assert validate_gstin_checksum("36AABCD4821M1Z89") is False

    def test_invalid_format(self):
        assert validate_gstin_checksum("36AABCD4821M1Z!") is False


class TestHSNSlabs:
    def test_hsn_slabs_loaded(self):
        assert len(HSN_SLABS) >= 30

    def test_required_hsn_codes(self):
        # Must have the trap-relevant HSN codes
        assert "1006" in HSN_SLABS  # Rice 5%
        assert "3004" in HSN_SLABS  # Medicaments 12%
        assert "8471" in HSN_SLABS  # IT hardware 18%
        assert "8504" in HSN_SLABS  # Transformers 18%
        assert "7308" in HSN_SLABS  # Steel structures 18%
        assert "9983" in HSN_SLABS  # IT services 18%
        assert "8703" in HSN_SLABS  # Passenger vehicles 28% (blocked)

    def test_hsn_rates_correct(self):
        assert HSN_SLABS["1006"]["rate_percent"] == 5
        assert HSN_SLABS["3004"]["rate_percent"] == 12
        assert HSN_SLABS["8471"]["rate_percent"] == 18
        assert HSN_SLABS["8504"]["rate_percent"] == 18
        assert HSN_SLABS["7308"]["rate_percent"] == 18
        assert HSN_SLABS["9983"]["rate_percent"] == 18
        assert HSN_SLABS["8703"]["rate_percent"] == 28

    def test_blocked_itc_flag(self):
        assert HSN_SLABS["8703"].get("blocked_u/s_17_5") is True
        assert HSN_SLABS["1006"].get("blocked_u/s_17_5") is False


class TestLineItem:
    def test_statutory_rate_lookup(self):
        item = LineItem(
            hs_code="3004",
            description="Medical supplies",
            quantity=10,
            unit_price=100,
            tax_rate_percent=28,
            taxable_amount=1000,
            cgst_amount=140,
            sgst_amount=140,
            igst_amount=0,
            total_amount=1280,
        )
        assert item.statutory_rate() == 12

    def test_overcharge_detection(self):
        item = LineItem(
            hs_code="3004",
            description="Medical supplies",
            quantity=10,
            unit_price=100,
            tax_rate_percent=28,  # Overcharged from 12%
            taxable_amount=1000,
            cgst_amount=140,
            sgst_amount=140,
            igst_amount=0,
            total_amount=1280,
        )
        assert item.is_overcharged() is True
        assert item.overcharge_amount() == 160.0  # (28-12)% * 1000 = 160

    def test_correct_rate_not_overcharged(self):
        item = LineItem(
            hs_code="3004",
            description="Medical supplies",
            quantity=10,
            unit_price=100,
            tax_rate_percent=12,  # Correct rate
            taxable_amount=1000,
            cgst_amount=60,
            sgst_amount=60,
            igst_amount=0,
            total_amount=1120,
        )
        assert item.is_overcharged() is False
        assert item.overcharge_amount() == 0.0

    def test_blocked_itc_detection(self):
        item = LineItem(
            hs_code="8703",
            description="Passenger vehicle",
            quantity=1,
            unit_price=1000000,
            tax_rate_percent=28,
            taxable_amount=1000000,
            cgst_amount=140000,
            sgst_amount=140000,
            igst_amount=0,
            total_amount=1280000,
        )
        assert item.is_blocked_itc() is True


class TestExtractedDocument:
    def test_totals_computation(self):
        items = [
            LineItem(
                hs_code="3004",
                description="Item 1",
                quantity=10,
                unit_price=100,
                tax_rate_percent=12,
                taxable_amount=1000,
                cgst_amount=60,
                sgst_amount=60,
                igst_amount=0,
                total_amount=1120,
            ),
            LineItem(
                hs_code="8471",
                description="Item 2",
                quantity=5,
                unit_price=200,
                tax_rate_percent=18,
                taxable_amount=1000,
                cgst_amount=90,
                sgst_amount=90,
                igst_amount=0,
                total_amount=1180,
            ),
        ]
        doc = ExtractedDocument(
            doc_id="DOC-001",
            source_file="inv.pdf",
            supplier_gstin="36AABCD4821M1ZL",
            supplier_name="Test Vendor",
            recipient_gstin="36AABCD4821M1ZL",
            line_items=items,
        )
        assert doc.total_taxable == 2000
        assert doc.total_cgst == 150
        assert doc.total_sgst == 150
        assert doc.total_amount == 2300


class TestForensicFinding:
    def test_finding_id_prefix(self):
        finding = ForensicFinding(
            finding_id="001",  # Should get FND- prefix
            severity="high",
            category="hsn_overcharge",
            recoverable_amount_inr=64000,
            involved_node_ids=["NODE-1", "NODE-2"],
            evidence_doc_id="DOC-001",
            statutory_reference="CGST Act s.12",
            explanation="Test",
            recommended_action="Test",
        )
        assert finding.finding_id == "FND-001"


class TestGraphPayload:
    def test_empty_payload(self):
        payload = GraphPayload()
        assert payload.nodes == []
        assert payload.edges == []
        assert payload.findings == []
        assert payload.summary_kpis.findings_count == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])