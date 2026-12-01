# PRISM Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a deterministic financial forensic engine for GST fraud detection with graph analysis, OCR, and automated recovery notice generation.

**Architecture:** A FastAPI service backed by `networkx` for graph analysis, `rapidocr-onnxruntime` for invoice OCR, and `ReportLab` for PDF reports.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic v2, NetworkX, RapidFuzz, ReportLab, rapidocr-onnxruntime, pypdfium2, Pillow.

**Spec:** PRISM Backend Requirements (see prompt).

## Global Constraints

- Backend: Python 3.11+, FastAPI, Pydantic v2, NetworkX, RapidFuzz, ReportLab, `rapidocr-onnxruntime` (CPU), Pillow.
- No paid services or external APIs (zero OpenAI, Anthropic, AWS, etc.).
- GSTIN validation (15-character Indian GSTIN checksum).
- Findings must be dynamically computed by `graph_engine.py`.

## Review Focus

1. **Circular Trading Detection:** Cycle detection must handle temporal windows (36-72 hours) and verify missing e-Way bills to avoid false positives on legitimate trade clusters.
2. **HSN Rate Accuracy:** Statutory HSN lookups must be exact (0%, 5%, 12%, 18%, 28%) and handle blocked ITC u/s 17(5) specifically for passenger vehicles (HSN 8703).
3. **Entity Resolution:** GSTIN variations and fuzzy vendor names must resolve correctly to avoid fragmented graphs.
4. **Rupee Calculation Integrity:** All forensic findings must calculate the exact `recoverable_amount_inr` to the rupee, matching the planted traps.
5. **OCR Robustness:** OCR should correctly identify tables and line items for HSN/Rate extraction from generating high-resolution PNGs.

---

### Task 1: Scaffolding & Requirements

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/README.md`

- [ ] **Step 1: Write requirements.txt**
Include `fastapi`, `uvicorn`, `pydantic`, `networkx`, `rapidfuzz`, `reportlab`, `rapidocr-onnxruntime`, `pypdfium2`, `pillow`, `pytest`, `httpx`.
- [ ] **Step 2: Initialize virtual environment**
Run: `python -m venv venv`
- [ ] **Step 3: Install dependencies**
Run: `./venv/Scripts/activate && pip install -r backend/requirements.txt`
- [ ] **Step 4: Commit scaffolding**

### Task 2: Data Models & HSN Reference

**Files:**
- Create: `backend/app/schemas.py`
- Create: `backend/data/hsn_slabs.json`

**Interfaces:**
- Produces: `LineItem`, `ExtractedDocument`, `ForensicFinding`, `GraphPayload` Pydantic models.

- [ ] **Step 1: Create `hsn_slabs.json` with 30+ real GST codes**
Include `8471` (18%), `3004` (12%), `8504` (18%), `7308` (18%), `9983` (18%), `1006` (5%), `8703` (28%, blocked).
- [ ] **Step 2: Define Pydantic v2 models in `schemas.py`**
- [ ] **Step 3: Add GSTIN checksum validation logic**
- [ ] **Step 4: Commit models**

### Task 3: Synthetic Trap Generator

**Files:**
- Create: `backend/generate_sample_data.py`
- Create: `backend/data/gstin_registry.json`

**Interfaces:**
- Produces: Clean baseline invoices, 7 specific forensic traps, and PNG tax invoice images.

- [ ] **Step 1: Implement `generate_sample_data.py`**
Deterministic generation of Deccan Precision Components Pvt Ltd dataset.
- [ ] **Step 2: Plant the 7 forensic traps**
Circular trading (14.6L), HSN Overcharge #1 (64k), HSN Overcharge #2 (39k), Missing GSTR-2B (1.44L), Cancelled GSTIN (81k), Split-Invoice, Fuzzy Duplicate.
- [ ] **Step 3: Render PNG invoices using Pillow**
Save metadata with exact pixel coordinates for bounding boxes.
- [ ] **Step 4: Commit generator**

### Task 4: Forensic Graph Engine

**Files:**
- Create: `backend/app/graph_engine.py`

**Interfaces:**
- Consumes: Models from `schemas.py` and data from generator.
- Produces: `ForensicSolver` class with detection methods.

- [ ] **Step 1: Implement `detect_circular_trading()`**
Using `nx.simple_cycles` + 72h window + zero e-Way bills.
- [ ] **Step 2: Implement `detect_itc_and_hsn_leakage()`**
Reconcile line-item rates against `hsn_slabs.json` and GSTR-2B.
- [ ] **Step 3: Implement `detect_duplicates_and_splits()`**
Catch fuzzy invoice duplicates and <50k split evasion.
- [ ] **Step 4: Verify solvers against generated traps**
- [ ] **Step 5: Commit graph engine**

### Task 5: OCR & Report Generation

**Files:**
- Create: `backend/app/ocr_engine.py`
- Create: `backend/app/report_gen.py`

- [ ] **Step 1: Implement OCR with `rapidocr-onnxruntime`**
- [ ] **Step 2: Implement PDF generator with `ReportLab`**
Generate "PRISM Recovery Notice" with exact rupee recovery and statutory references.
- [ ] **Step 3: Commit OCR and report modules**

### Task 4: FastAPI Endpoints

**Files:**
- Create: `backend/app/main.py`

- [ ] **Step 1: Implement FastAPI endpoints**
Health check, sample audit, file upload, image serving, notice PDF generation.
- [ ] **Step 2: Enable CORS for all origins**
- [ ] **Step 3: Commit API layer**

### Task 5: Full Integration Tests

**Files:**
- Create: `backend/tests/test_forensics.py`

- [ ] **Step 1: Write integration tests for all 7 traps**
- [ ] **Step 2: Verify OCR upload to graph payload flow**
- [ ] **Step 3: Run pytest and fix any failures**
- [ ] **Step 4: Final commit**
