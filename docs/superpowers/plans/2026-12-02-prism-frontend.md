# PRISM Frontend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the PRISM Next.js forensic intelligence dashboard that visualizes the backend's fraud graph, findings, evidence images, and live OCR uploads.

**Architecture:** Next.js 15 App Router SPA with one client-side data store (SWR-less: plain fetch + React state) fed by the FastAPI backend. The force graph, KPI header, findings feed, and evidence inspector all read from one `GraphPayload` state object. All backend-coupled components are client components.

**Tech Stack:** Next.js 15 (App Router), TypeScript, Tailwind CSS v4, react-force-graph-2d (dynamic import, ssr:false).

**Spec:** `CLAUDE.md.txt` + the frontend requirements in this session (PRISM brand, judge-first UX, graph + findings + evidence inspector + upload).

## Global Constraints

- Next.js (App Router), TypeScript, Tailwind CSS, `react-force-graph-2d` loaded via `next/dynamic` with `ssr: false`.
- Zero paid services; everything talks to the local FastAPI backend at `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).
- `npm run build` must pass with zero TypeScript/Next.js errors.
- Brand everything as PRISM; judge must grasp value within 5 seconds of cold open.

## Review Focus

1. **Graph crash on SSR / missing window** — `react-force-graph-2d` must never be imported at module top level; every page that renders it must be a client component with dynamic import. Test: `npm run build` passes with the graph page in the build.
2. **Backend down** — every fetch path must render a readable error state ("Backend offline — start uvicorn"), never a white screen. Test: load page with API URL pointing at a dead port.
3. **bbox scaling** — evidence_bbox is in the source PNG's pixel space (1200×1600); the canvas overlay must scale boxes when the displayed image is any other size. Test: render inspector against a 1200×1600 image with CSS width ≠ 1200.
4. **Indian rupee formatting** — amounts must use `Intl.NumberFormat('en-IN')` (₹4,40,000 not ₹440,000). Test: `formatINR(440000) === '₹4,40,000'`.
5. **Empty findings / empty graph after a filter** — toggling "Fraud Rings Only" on a payload with no flagged nodes must show an empty-state message, not a blank canvas. Test: filter functions on a payload with zero flagged edges return empty array without throwing.

---

### Task 1: Scaffold Next.js app + TS API types

**Files:**
- Create: `frontend/` (next scaffold, trimmed)
- Create: `frontend/src/types/api.ts`
- Create: `frontend/src/lib/api.ts`
- Create: `frontend/src/lib/format.ts`
- Create: `frontend/.env.local`
- Test: `frontend/src/lib/__tests__/format.test.ts`

**Interfaces:**
- Consumes: backend `GraphPayload` shapes verified this session:
  - Node: `{node_id, gstin|null, name, node_type: 'company'|'vendor', metadata: {gstin_status?, cancellation_date?}}`
  - Edge: `{source, target, edge_type: 'invoice'|'bank_transfer', amount_inr, invoice_date, doc_id, metadata: {taxable_inr?, tax_inr?, e_way_bill_no?, hs_codes?, is_trap?, trap_type?, gstr2b_matched?}}` (bank edges wrap ref_invoice in `metadata.metadata`)
  - Finding: `{finding_id, severity: 'critical'|'high'|'medium'|'low', category: 'circular_trading'|'hsn_overcharge'|'blocked_itc_missing_gstr2b'|'cancelled_gstin'|'split_invoice_evasion'|'fuzzy_duplicate', recoverable_amount_inr, involved_node_ids, evidence_doc_id, evidence_bbox, statutory_reference, explanation, recommended_action}`
  - KPIs: `{total_invoices, total_vendors, total_taxable_inr, total_tax_inr, findings_count, total_recoverable_inr, critical_findings, high_findings}`
- Produces: `GraphPayload`, `GraphNode`, `GraphEdge`, `ForensicFinding`, `SummaryKPIs` types in `src/types/api.ts`; `apiUrl(path)` helper; `fetchSampleAudit()`, `uploadInvoices(files)`, `documentImageUrl(docId)`, `noticePdfUrl(findingId)` in `src/lib/api.ts`; `formatINR(n)` in `src/lib/format.ts`.

- [ ] **Step 1: Scaffold**
Run: `cd frontend && npx create-next-app@latest . --ts --tailwind --app --eslint --no-src-dir=false --import-alias "@/*" --use-npm --yes` (in `frontend/`, non-interactive flags)
- [ ] **Step 2: Write types + api client + formatINR**
`formatINR` uses `Intl.NumberFormat('en-IN', {maximumFractionDigits: 0})` prefixed with `₹`.
- [ ] **Step 3: Write vitest test for formatINR**
`expect(formatINR(440000)).toBe('₹4,40,000')`
Run: `npx vitest run`
Expected: PASS
- [ ] **Step 4: `npm run build` passes**
- [ ] **Step 5: Commit**

### Task 2: Data hook + page shell + KPI header

**Files:**
- Create: `frontend/src/hooks/useAudit.ts`
- Create: `frontend/src/app/page.tsx` (replace scaffold)
- Create: `frontend/src/components/KpiHeader.tsx`
- Test: manual — `npm run dev` against running backend shows 4 KPIs

**Interfaces:**
- Consumes: `fetchSampleAudit` from Task 1.
- Produces: `useAudit()` hook returning `{payload, loading, error, refresh, uploadFiles}`; `KpiHeader({kpis: SummaryKPIs})` rendering Total Recoverable Cash, Circular Trading Exposure (sum of circular_trading findings), Blocked/At-Risk ITC (sum of blocked_itc_missing_gstr2b + cancelled_gstin), Documents Audited (total_invoices).

- [ ] **Step 1: useAudit hook** — fetch on mount, expose refresh + uploadFiles (POST FormData to `/api/audit/upload`).
- [ ] **Step 2: page.tsx** — dark PRISM theme shell, hero button "Run Sample MSME Audit" that calls refresh, auto-loads sample on mount.
- [ ] **Step 3: KpiHeader** — 4 stat tiles, Indian-numbered rupees, error state when backend offline.
- [ ] **Step 4: Manual verify with dev server + `npm run build`**
- [ ] **Step 5: Commit**

### Task 3: Force graph with filters + node highlighting

**Files:**
- Create: `frontend/src/components/ForensicGraph.tsx`
- Test: build passes; manual interaction

**Interfaces:**
- Consumes: `GraphPayload`, finding categories to color nodes/edges.
- Produces: `ForensicGraph({payload, onFocusNode})` — dynamic-imported `react-force-graph-2d` (ssr:false), ResizeObserver container, 3 filter toggles (All Entities / Fraud Rings Only / ITC & Tax Leakage Only), ring nodes+edges crimson with pulsing glow + directional particles, amber for HSN/ITC, click-to-focus, `onFocusNode(finding)` callback when a flagged node is clicked.

- [ ] **Step 1: ForensicGraph component** with dynamic import wrapper `const ForceGraph2D = dynamic(() => import('react-force-graph-2d'), {ssr: false})` (note: for named default export use `dynamic(() => import('react-force-graph-2d').then(m => m.default), {ssr:false})`).
- [ ] **Step 2: Filters + coloring + particles** — filter logic in `useMemo`; ring = nodes in `involved_node_ids` of circular_trading findings; amber = nodes of hsn_overcharge/blocked_itc/cancelled findings.
- [ ] **Step 3: Node click → onFocusNode with the node's finding (first match).**
- [ ] **Step 4: `npm run build` passes, manual graph interaction works.**
- [ ] **Step 5: Commit**

### Task 4: Findings feed + evidence inspector with bbox overlay + PDF download

**Files:**
- Create: `frontend/src/components/FindingsFeed.tsx`
- Create: `frontend/src/components/EvidenceInspector.tsx`
- Test: manual + build

**Interfaces:**
- Consumes: `documentImageUrl`, `noticePdfUrl` from Task 1; findings from payload.
- Produces: `FindingsFeed({findings, onSelect})` — severity-sorted cards; `EvidenceInspector({finding})` — split-screen panel: left = `<img src={documentImageUrl}>` with absolutely-positioned red `<div>` boxes scaled by `img.naturalWidth` vs CSS width (pure DOM, no canvas dependency), right = deterministic audit breakdown (Billed vs Statutory, GSTIN status, GSTR-2B match from edge metadata) + "Download Legal Debit Note (PDF)" `<a href={noticePdfUrl(finding.finding_id)} download>`.

- [ ] **Step 1: FindingsFeed** — cards with severity color, category label, recoverable amount, click → onSelect(finding).
- [ ] **Step 2: EvidenceInspector** — image + scaled bbox overlay (useEffect on image load to compute scale), audit breakdown rows, PDF download button.
- [ ] **Step 3: Wire feed→inspector in page.tsx split-screen layout; graph node click also opens inspector.**
- [ ] **Step 4: `npm run build` passes; manual: click circular_trading finding → invoice image with red box over the offending line item; PDF downloads.**
- [ ] **Step 5: Commit**

### Task 5: Upload drawer + polish + final build

**Files:**
- Create: `frontend/src/components/UploadDrawer.tsx`
- Modify: `frontend/src/app/page.tsx`, `frontend/src/app/layout.tsx` (metadata/branding)
- Test: manual + `npm run build`

**Interfaces:**
- Consumes: `useAudit().uploadFiles` from Task 2.
- Produces: `UploadDrawer({open, onClose, onUploaded})` — drag-and-drop zone + file picker, accepts .png/.jpg/.jpeg/.pdf/.csv, shows loading state ("Running RapidOCR + graph analysis…"), calls onUploaded(payload) to swap graph/findings.

- [ ] **Step 1: UploadDrawer** with drag-drop + progress state.
- [ ] **Step 2: Wire into page.tsx (header "Upload Invoices" button), layout.tsx PRISM metadata.**
- [ ] **Step 3: `npm run build` — zero errors; manual end-to-end: upload a trap invoice PNG, see findings update.**
- [ ] **Step 4: Commit**
