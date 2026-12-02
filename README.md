# PRISM — Deterministic Financial Forensic & Tax Leakage Graph Engine

![PRISM Logo](frontend/public/globe.svg)

## 📊 Project Overview

PRISM is a **deterministic** financial forensic engine that detects fraud patterns in Indian GST invoices. It combines symbolic rule-checking with graph-based anomaly detection to identify:

- **Circular trading rings** (₹14.6L circular cycle)
- **HSN rate overcharges** (₹64K on medicaments, ₹39K on rice)
- **Missing GSTR-2B ITC** (₹1.44L across 2 invoices)
- **Cancelled GSTIN ITC risk** (₹81K)
- **Split-invoice e-Way bill evasion** (₹98.1K across 2 invoices)
- **Fuzzy duplicate billing** (₹1.12L with near-identical invoice numbers)

## 🏗️ Architecture

```mermaid
graph TB
    subgraph Frontend (Next.js 15)
        UI["Dashboard UI (React + Tailwind)"]
        Graph["Force Graph (react-force-graph-2d)"]
        Inspector["Evidence Inspector"]
        Drawer["Upload Drawer (drag-and-drop)"]
    end
    subgraph Backend (FastAPI + Python)
        API["REST API (5 endpoints)"]
        GraphEngine["NetworkX MultiDiGraph Engine"]
        OCR["RapidOCR + pypdfium2 Ingestion"]
        Models["GSTIN Checksum + HSN Rules"]
        Algorithms["Circular Trade / HSN Leakage / Duplicate/Split"]
    end
    subgraph Data ["Generated Dataset"]
        Traps["13 Planted Forensic Traps"]
        Invoices["35 Clean + 13 Trap Invoices"]
        CSVs["GSTR-2B + Bank Statements"]
        Registry["GSTIN Registry (15 entries)"]
    end
    UI --> API --> GraphEngine --> Traps
    OCR --> GraphEngine
    CSVs --> GraphEngine
```

## 🚀 Quick Start

### Local Development

```bash
# 1. Backend
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python generate_sample_data.py   # generates dataset + PNGs
uvicorn app.main:app --reload    # serves on http://localhost:8000

# 2. Frontend
cd frontend
npm install
cp .env.local.example .env.local  # set NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev   # serves on http://localhost:3000
```

### Production Deployment

#### Hugging Face Spaces (Free CPU Tier)
```bash
# 1. Build and push Docker image
cd backend
docker build -t prism-backend .
docker tag prism-backend username/prism-backend
docker push username/prism-backend

# 2. Create Space
# - Runtime: CPU
# - Add Space variable: PORT=7860
# - Add Space secret: HF_TOKEN (for docker push)

# 3. Expose the app
# The Dockerfile runs `uvicorn app.main:app --port 7860`
# Access at: https://username-hfspaces.hf.space
```

#### Vercel (Frontend)
```bash
# 1. Push to GitHub
git push origin main

# 2. Import to Vercel
# - Framework: Next.js
# - Root Directory: frontend
# - Add environment variable: NEXT_PUBLIC_API_URL=https://prism-backend-xxx.vercel.app
# - Deploy
```

## 📁 Repository Structure

```
prism/
├── backend/          # Python/FastAPI backend
│   ├── app/          # App code (main.py, graph_engine.py, ocr_engine.py, report_gen.py)
│   ├── data/         # Dataset (sample/ with PNGs, CSVs, registry)
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/         # Next.js 15 frontend
│   ├── src/          # TypeScript + Tailwind source
│   │   ├── app/      # Page router (Dashboard, KpiHeader, ForensicGraph, etc.)
│   │   ├── components/  # Reusable UI components
│   │   ├── hooks/    # useAudit, etc.
│   │   └── lib/      # api.ts, format.ts
│   └── package.json
├── docs/superpowers/plans/  # Implementation plans
├── pytest/          # 50 integration tests
└── README.md
```

## ✅ Verification

```bash
# Run all tests
cd backend && python -m pytest tests/  # 50 tests pass
cd frontend && npm run build          # 0 TypeScript errors
npm run test                         # 5/5 formatINR vitest tests pass
```

## 📦 What's Included

- **35 clean + 13 trap invoices** rendered as 96 PNGs with bounding-box metadata
- **7 fraud patterns** with exact rupee totals programmatically verifiable
- **NetworkX graph** with 16 nodes + 96 edges (15 vendors + Deccan)
- **RapidOCR live ingestion** from uploaded PNG/PDF/CSV
- **ReportLab PDF** generation for each finding
- **GSTIN Modulus-37-36 checksum** (validates real GSTINs, flags fakes)
- **Indian rupee formatting** (`Intl.NumberFormat('en-IN')`)
- **Full e2e test suite** (50 pytest + 5 vitest)

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11, FastAPI, Pydantic v2, NetworkX, RapidFuzz, RapidOCR, ReportLab |
| Frontend | Next.js 15, TypeScript, Tailwind CSS v4, react-force-graph-2d |
| Dataset | 35 clean + 13 trap invoices (PNG + metadata), GSTR-2B CSV, Bank CSV, GSTIN Registry |
| Deployment | Docker (Hugging Face Spaces), Vercel |

## 📜 License

MIT License. Free for commercial and research use.
EOF