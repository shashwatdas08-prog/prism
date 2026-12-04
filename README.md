# PRISM — Automated GST Fraud & Tax Leakage Finder

> **Spot fake invoices, circular trading, and tax overcharges in seconds—with visual proof and ready-to-send legal notices.**

---

## What Problem Does PRISM Solve?

Indian businesses lose lakhs of rupees every year because of:
- **Vendors charging the wrong GST rate** (for example, billing 18% on items that legally carry 5% or 12%).
- **Missing or invalid tax credits (ITC)** from vendors who never filed GSTR-2B or whose GSTIN is already cancelled.
- **Circular trading rings**, where shell companies pass invoices in a loop to inflate turnover or generate fake tax credits.
- **Duplicate or split bills** designed to charge twice or stay under the ₹50,000 e-Way bill limit.

Checking hundreds of PDFs and spreadsheets by hand takes days, and standard AI chatbots often guess or get tax math wrong. **PRISM checks every number using exact GST rules and network graphs**, shows you the exact spot on the scanned invoice, and builds a legal debit note PDF in one click.

---

## Judge's Walkthrough: How to Operate the Site

Follow these 5 quick steps once the app is open at **http://localhost:3000**:

### Step 1 — Load the Demo Audit
- When the site opens, you will see a welcome card.
- Click **`Run Demo Case (48 Invoices)`** to run the engine on a realistic sample company (**Deccan Precision Components Pvt Ltd**, 48 Q3 FY25-26 invoices).

### Step 2 — Check the Top Money Summary
- Look at the 4 summary cards at the top:
  - **Net recoverable:** Total unique rupees you can recover (if one invoice has two errors, PRISM never double-counts it).
  - **Circular trading exposure:** Total value spinning inside closed vendor loops and the tax at risk.
  - **Blocked / at-risk ITC:** Tax credit blocked due to missing GSTR-2B filings or cancelled vendor GSTINs.
  - **Audit scope:** Total invoices, vendors, and taxable value checked.

### Step 3 — Explore the Interactive Network Graph
- On the left is the **Interactive Forensic Network**:
  - **Teal circle:** The main company (Deccan).
  - **Red circles & dashed red loops:** Vendors caught in a **circular trading ring**.
  - **Amber circles:** Vendors with other tax or invoice problems.
- **Try this:**
  - Hover over any circle to see the vendor's name, GSTIN, and number of issues.
  - Click **`Show bank transfers`** above the graph to overlay payment flows.
  - Click any red or amber circle to jump directly to its top finding.
- Scroll just below the graph to see **Recovery by risk type** (bar chart) and **Audit coverage** (donut chart showing % of flagged invoices).

### Step 4 — Inspect Visual Proof & Download a Legal PDF
- On the right is the **Findings** list, sorted from highest severity and rupee amount down.
- Use the **category chips** (`Circular`, `HSN`, `ITC / 2B`, `Cancelled`, `Split`, `Duplicate`) or the **Severity** dropdown to filter.
- Click any finding card to open the **Evidence Inspector** panel:
  - **`Scanned` tab:** Shows the actual invoice image with a **red box** highlighting the exact suspicious line item.
  - **`Extracted` tab:** Shows **Billed tax vs. Legal tax**, recoverable rupees, and the exact GST rule violated.
  - Click **`Download legal debit note (PDF)`** to generate a ready-to-use A4 GST recovery notice PDF.
  - Use **`← Previous`** and **`Next →`** at the bottom to step through every finding.

### Step 5 — Test Live Invoice Upload (OCR)
- Click **`Upload Invoices`** in the top-right header.
- Drag and drop any **PNG, JPG, or PDF** invoice (up to 10 MB) and click **`Analyse`**.
- PRISM runs **RapidOCR** locally on your machine, extracts line items and HSN codes, checks statutory GST rates, and updates the dashboard. *(Note: Live uploads run OCR + HSN rate checks; GSTR-2B, bank matching, and ring detection require the full multi-party dataset in the demo case.)*

---

## What PRISM Catches (6 Fraud & Error Checks)

| Check | Plain-English Meaning | How PRISM Catches It |
|---|---|---|
| **Circular Trading** | Vendors invoicing each other in a closed circle | Finds loops in a `NetworkX` vendor-invoice graph |
| **HSN Rate Overcharge** | Charging a higher GST % than allowed for an item | Compares invoice HSN rates against statutory slabs (`hsn_slabs.json`) |
| **Missing GSTR-2B / Blocked ITC** | Claiming tax credit the vendor never reported | Cross-checks purchase bills against GSTR-2B records |
| **Cancelled GSTIN** | Buying from a vendor whose tax ID is inactive | Validates GSTIN checksums (MOD 37-36) and checks cancellation dates |
| **Split-Invoice Evasion** | Splitting one order into bills under ₹50,000 | Detects same-day, same-vendor invoices dodging e-Way bill rules |
| **Duplicate Billing** | Billing the same order twice with tweaked invoice IDs | Uses `RapidFuzz` text matching + amount/vendor checks |

---

## How It Works (Architecture)

```mermaid
flowchart LR
    subgraph Frontend["Web Dashboard (Next.js 16 + React 19 + Tailwind CSS v4)"]
        UI["Welcome Card & KPI Summary"]
        Graph["Interactive Network Graph"]
        Feed["Findings List & Filters"]
        Inspector["X-Ray Image Viewer + Red BBox"]
        Upload["Drag-and-Drop Invoice Uploader"]
    end

    subgraph Backend["Forensic API (FastAPI + Python)"]
        API["5 REST Endpoints"]
        Engine["NetworkX Graph & GST Rule Engine"]
        OCR["RapidOCR + PDF Reader (pypdfium2)"]
        PDF["ReportLab Legal PDF Generator"]
    end

    UI <--> API
    Graph <--> API
    Inspector <--> API
    Upload --> API
    API --> Engine
    API --> OCR
    API --> PDF
```

---

## Tech Stack

- **Frontend:** Next.js `16.4.6`, React `19.3.0`, TypeScript, Tailwind CSS `4.3.3`, `react-force-graph-2d`
- **Backend:** Python `3.11+`, FastAPI `0.115.0`, Uvicorn `0.30.0`, Pydantic `2.9.2`
- **Forensics, OCR & PDF:** NetworkX `3.3`, RapidFuzz `3.10.0`, RapidOCR ONNX Runtime `1.4.4`, `pypdfium2`, Pillow `10.4.0`, ReportLab `4.2.5`
- **Tests:** Pytest `8.3.2` + HTTPX `0.27.2` (50 automated tests)

---

## Run Locally

You need **Python 3.11+** and **Node.js 20+**. Open two terminals:

### 1. Start the Backend (`http://127.0.0.1:8000`)

**Windows (PowerShell):**
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**macOS / Linux:**
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Start the Frontend (`http://localhost:3000`)

```bash
cd frontend
npm install
npm run dev
```

Make sure `frontend/.env.local` contains:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Then open **http://localhost:3000** (backend API docs are at **http://127.0.0.1:8000/docs**).

---

## API Endpoints

| Method | Endpoint | What It Does |
|---|---|---|
| `GET` | `/api/health` | Checks if the backend server is up |
| `GET` | `/api/audit/sample` | Runs the forensic engine on the bundled 48-invoice sample dataset |
| `POST` | `/api/audit/upload` | Runs RapidOCR + HSN checks on uploaded PNG/JPG/PDF invoices |
| `GET` | `/api/documents/{doc_id}/image` | Returns the invoice PNG for the X-Ray Evidence Inspector |
| `GET` | `/api/notice/{finding_id}/pdf` | Generates and downloads the A4 GST debit note PDF |

---

## Run Tests & Checks

```bash
# Backend (50 integration, schema, OCR & PDF tests)
cd backend
python -m pytest tests -q

# Frontend (build & lint)
cd frontend
npm run build
npm run lint
```

---

## Repository Structure

```text
PRISM_Final/
├── backend/
│   ├── app/                  # FastAPI routes, NetworkX engine, RapidOCR, ReportLab PDF
│   ├── data/                 # HSN tax slabs + bundled 48-invoice Q3 FY25-26 sample dataset
│   ├── tests/                # 50 pytest tests
│   ├── generate_sample_data.py
│   ├── requirements.txt
│   └── Dockerfile            # Docker setup (port 7860 for Hugging Face Spaces)
├── frontend/
│   ├── src/
│   │   ├── app/              # Next.js App Router pages & theme tokens
│   │   ├── components/       # Header, KPIs, Graph, Charts, Findings, Evidence Inspector, Upload
│   │   ├── hooks/            # Audit state hook
│   │   ├── lib/              # API client & INR formatting helpers
│   │   └── types/            # TypeScript API types
│   └── package.json
├── vercel.json               # Vercel deployment config
└── README.md
```

---

## License

MIT License.
