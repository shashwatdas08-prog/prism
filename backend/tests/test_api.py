"""Tests for FastAPI endpoints."""
from __future__ import annotations

import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


class TestHealth:
    def test_health_check(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "PRISM" in data["service"]


class TestSampleAudit:
    def test_sample_audit_returns_payload(self, client):
        resp = client.get("/api/audit/sample")
        assert resp.status_code == 200
        data = resp.json()
        assert "nodes" in data
        assert "edges" in data
        assert "findings" in data
        assert "summary_kpis" in data

    def test_sample_audit_finds_traps(self, client):
        resp = client.get("/api/audit/sample")
        data = resp.json()
        categories = {f["category"] for f in data["findings"]}
        assert "circular_trading" in categories
        assert "hsn_overcharge" in categories
        assert "cancelled_gstin" in categories
        assert data["summary_kpis"]["findings_count"] >= 7


class TestDocumentImage:
    def test_serve_invoice_image(self, client):
        resp = client.get("/api/documents/INV/25-26/910/image")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/png"
        assert resp.content[:4] == b"\x89PNG"

    def test_missing_image_404(self, client):
        resp = client.get("/api/documents/INV/99-99/999/image")
        assert resp.status_code == 404


class TestNoticePDF:
    def test_notice_pdf_for_finding(self, client):
        sample = client.get("/api/audit/sample").json()
        finding_id = sample["findings"][0]["finding_id"]
        resp = client.get(f"/api/notice/{finding_id}/pdf")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "application/pdf"
        assert resp.content[:4] == b"%PDF"

    def test_notice_pdf_unknown_finding_404(self, client):
        resp = client.get("/api/notice/FND-DOES-NOT-EXIST/pdf")
        assert resp.status_code == 404


class TestUpload:
    def test_upload_invoice_png(self, client):
        img_path = Path(__file__).parent.parent / "data" / "sample" / "images" / "INV_25_26_910.png"
        with open(img_path, "rb") as f:
            resp = client.post(
                "/api/audit/upload",
                files=[("files", ("INV_25_26_910.png", f, "image/png"))],
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "findings" in data
        assert "summary_kpis" in data

    def test_upload_no_files_400(self, client):
        resp = client.post("/api/audit/upload", files=[])
        assert resp.status_code in (400, 422)

    def test_upload_bad_content_400(self, client):
        resp = client.post(
            "/api/audit/upload",
            files=[("files", ("notes.txt", b"not an invoice", "text/plain"))],
        )
        assert resp.status_code == 400
