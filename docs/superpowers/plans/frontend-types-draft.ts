// PRISM — TypeScript types matching the FastAPI backend payloads 1:1
// Verified against live `GET /api/audit/sample` response.

export type NodeType = "company" | "vendor";
export type EdgeType = "invoice" | "bank_transfer";
export type Severity = "critical" | "high" | "medium" | "low";
export type FindingCategory =
  | "circular_trading"
  | "hsn_overcharge"
  | "blocked_itc_missing_gstr2b"
  | "cancelled_gstin"
  | "split_invoice_evasion"
  | "fuzzy_duplicate";

export interface GraphNode {
  node_id: string;
  gstin: string | null;
  name: string;
  node_type: NodeType;
  metadata: {
    gstin_status?: string;
    cancellation_date?: string;
    [k: string]: unknown;
  };
}

export interface GraphEdge {
  source: string;
  target: string;
  edge_type: EdgeType;
  amount_inr: number;
  invoice_date: string | null;
  doc_id: string | null;
  metadata: {
    // invoice edges
    taxable_inr?: number;
    tax_inr?: number;
    e_way_bill_no?: string | null;
    hs_codes?: string[];
    is_trap?: boolean;
    trap_type?: string | null;
    gstr2b_matched?: boolean;
    line_items?: Record<string, unknown>[];
    // bank edges (backend nests ref_invoice one level deep)
    metadata?: { ref_invoice?: string };
    [k: string]: unknown;
  };
}

export interface ForensicFinding {
  finding_id: string;
  severity: Severity;
  category: FindingCategory;
  recoverable_amount_inr: number;
  involved_node_ids: string[];
  evidence_doc_id: string;
  evidence_bbox: number[];
  statutory_reference: string;
  explanation: string;
  recommended_action: string;
}

export interface SummaryKPIs {
  total_invoices: number;
  total_vendors: number;
  total_taxable_inr: number;
  total_tax_inr: number;
  findings_count: number;
  total_recoverable_inr: number;
  critical_findings: number;
  high_findings: number;
}

export interface GraphPayload {
  nodes: GraphNode[];
  edges: GraphEdge[];
  findings: ForensicFinding[];
  summary_kpis: SummaryKPIs;
}
