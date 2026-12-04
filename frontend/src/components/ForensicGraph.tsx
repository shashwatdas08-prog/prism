"use client";

import { useMemo, useState, useRef, useEffect, useCallback } from "react";
import dynamic from "next/dynamic";
import type { EdgeType, ForensicFinding, GraphPayload, GraphNode } from "@/types/api";
import { formatINR2 } from "@/lib/format";
import { sortFindings } from "@/lib/findings";

// Dynamically import react-force-graph-2d to avoid SSR issues with canvas/window
const ForceGraph2D = dynamic(() => import("react-force-graph-2d"), {
  ssr: false,
  loading: () => (
    <div className="flex h-[520px] w-full items-center justify-center bg-surface-muted text-xs text-muted">
      Loading interactive network graph…
    </div>
  ),
});

interface ForensicGraphProps {
  payload: GraphPayload;
  selectedFinding: ForensicFinding | null;
  onSelectFinding: (finding: ForensicFinding) => void;
  onRunSample: () => void;
  onOpenUpload: () => void;
}

interface NodeObject extends GraphNode {
  id: string;
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
}

interface LinkObject {
  source: string | NodeObject;
  target: string | NodeObject;
  type: EdgeType;
  amount: number;
  docId: string | null;
  isRing?: boolean;
}

export function ForensicGraph({ payload, selectedFinding, onSelectFinding, onRunSample, onOpenUpload }: ForensicGraphProps) {
  const [showPayments, setShowPayments] = useState(false);
  const [hoveredNode, setHoveredNode] = useState<NodeObject | null>(null);
  const fgRef = useRef<any>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const [dimensions, setDimensions] = useState({ width: 860, height: 560 });

  const isEmpty = payload.nodes.length === 0;

  useEffect(() => {
    const updateDimensions = () => {
      if (containerRef.current) {
        setDimensions({
          width: containerRef.current.clientWidth || 860,
          height: 560,
        });
      }
    };
    updateDimensions();
    window.addEventListener("resize", updateDimensions);
    return () => window.removeEventListener("resize", updateDimensions);
  }, []);

  const company = useMemo(
    () => payload.nodes.find((node) => node.node_type === "company") ?? payload.nodes[0],
    [payload.nodes],
  );

  const ringFindings = useMemo(
    () => payload.findings.filter((finding) => finding.category === "circular_trading"),
    [payload.findings],
  );

  const ringNodes = useMemo(
    () => new Set(ringFindings.flatMap((finding) => finding.involved_node_ids)),
    [ringFindings],
  );

  const flaggedNodes = useMemo(
    () => new Set(payload.findings.flatMap((finding) => finding.involved_node_ids)),
    [payload.findings],
  );

  const selectedNodes = useMemo(
    () => new Set(selectedFinding?.involved_node_ids ?? []),
    [selectedFinding],
  );

  const graphData = useMemo(() => {
    const nodes: NodeObject[] = payload.nodes.map((n) => ({
      ...n,
      id: n.node_id,
    }));

    const links: LinkObject[] = [];
    const addedLinks = new Set<string>();

    for (const edge of payload.edges) {
      if (edge.edge_type !== "invoice" && edge.edge_type !== "bank_transfer") continue;
      if (!showPayments && edge.edge_type === "bank_transfer") continue;

      const linkKey = `${edge.source}-${edge.target}-${edge.edge_type}`;
      if (addedLinks.has(linkKey)) continue;
      addedLinks.add(linkKey);

      const isRingLink =
        edge.edge_type === "invoice" &&
        ringNodes.has(edge.source) &&
        ringNodes.has(edge.target);

      links.push({
        source: edge.source,
        target: edge.target,
        type: edge.edge_type,
        amount: edge.amount_inr,
        docId: edge.doc_id,
        isRing: isRingLink,
      });
    }

    return { nodes, links };
  }, [payload, showPayments, ringNodes]);

  const findingsForNode = useCallback(
    (nodeId: string) =>
      payload.findings.filter((finding) => finding.involved_node_ids.includes(nodeId)),
    [payload.findings],
  );

  const handleNodeClick = useCallback(
    (node: any) => {
      const typedNode = node as NodeObject;
      const matches = findingsForNode(typedNode.node_id);
      if (matches.length === 0) return;
      onSelectFinding(sortFindings(matches)[0]);

      if (fgRef.current && typedNode.x !== undefined && typedNode.y !== undefined) {
        fgRef.current.centerAt(typedNode.x, typedNode.y, 600);
        fgRef.current.zoom(1.5, 600);
      }
    },
    [findingsForNode, onSelectFinding],
  );

  const paintNode = useCallback(
    (node: any, ctx: CanvasRenderingContext2D, globalScale: number) => {
      const typedNode = node as NodeObject;
      const isCompany = typedNode.node_id === company?.node_id;
      const isRing = ringNodes.has(typedNode.node_id);
      const isFlagged = flaggedNodes.has(typedNode.node_id);
      const isSelected = selectedNodes.has(typedNode.node_id);
      const isHovered = hoveredNode?.node_id === typedNode.node_id;

      const baseR = isCompany ? 22 : isRing ? 12 : isFlagged ? 10 : 8;
      const radius = baseR / globalScale;

      if (isRing || isSelected || isHovered) {
        ctx.beginPath();
        ctx.arc(typedNode.x!, typedNode.y!, radius + (5 / globalScale), 0, 2 * Math.PI, false);
        ctx.fillStyle = isRing ? "rgba(180, 35, 24, 0.2)" : "rgba(15, 118, 110, 0.25)";
        ctx.fill();
      }

      ctx.beginPath();
      ctx.arc(typedNode.x!, typedNode.y!, radius, 0, 2 * Math.PI, false);
      ctx.fillStyle = isCompany
        ? "#0f766e"
        : isRing
          ? "#b42318"
          : isFlagged
            ? "#b45309"
            : "#64748b";
      ctx.fill();
      ctx.lineWidth = (isSelected || isHovered ? 3 : 2) / globalScale;
      ctx.strokeStyle = "#ffffff";
      ctx.stroke();

      const label = typedNode.name.length > 20 ? `${typedNode.name.slice(0, 19)}…` : typedNode.name;
      const fontSize = 11 / globalScale;
      ctx.font = `${isRing || isCompany ? "600" : "500"} ${fontSize}px Inter, sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "top";

      const textWidth = ctx.measureText(label).width;
      ctx.fillStyle = "rgba(15, 23, 42, 0.9)";
      ctx.beginPath();
      const paddingX = 6 / globalScale;
      const paddingY = 4 / globalScale;
      const boxWidth = textWidth + paddingX * 2;
      const boxHeight = fontSize + paddingY * 2;
      const boxX = typedNode.x! - boxWidth / 2;
      const boxY = typedNode.y! + radius + (3 / globalScale);
      const radiusPill = 4 / globalScale;
      ctx.roundRect(boxX, boxY, boxWidth, boxHeight, radiusPill);
      ctx.fill();

      ctx.fillStyle = "#f8fafc";
      ctx.fillText(label, typedNode.x!, boxY + paddingY);
    },
    [company?.node_id, ringNodes, flaggedNodes, selectedNodes, hoveredNode],
  );

  return (
    <section className="rounded-lg border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-ink">Interactive Forensic Network</h2>
          <p className="mt-0.5 text-xs text-muted">
            Powered by force simulation · {payload.nodes.length} entities · {ringFindings.length} circular rings detected
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowPayments((val) => !val)}
            aria-pressed={showPayments}
            className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
              showPayments
                ? "border-brand-line bg-brand-soft text-brand-strong"
                : "border-line bg-surface text-muted hover:text-ink"
            }`}
          >
            {showPayments ? "Bank transfers shown" : "Show bank transfers"}
          </button>
        </div>
      </div>

      <div
        ref={containerRef}
        className="relative mt-3 overflow-hidden rounded-lg border border-line bg-surface-muted"
        style={{ height: 560 }}
      >
        <ForceGraph2D
          ref={fgRef}
          width={dimensions.width}
          height={dimensions.height}
          graphData={graphData}
          nodeId="id"
          nodeVal={(node: any) => (node.node_type === "company" ? 25 : 12)}
          nodeCanvasObject={paintNode}
          nodePointerAreaPaint={(node: any, color, ctx) => {
            ctx.fillStyle = color;
            ctx.beginPath();
            ctx.arc(node.x, node.y, 16, 0, 2 * Math.PI, false);
            ctx.fill();
          }}
          onNodeClick={handleNodeClick}
          onNodeHover={(node: any) => setHoveredNode(node || null)}
          linkColor={(link: any) =>
            link.isRing === true
              ? "#b42318"
              : link.type === "bank_transfer"
                ? "#0f766e"
                : selectedFinding && link.docId === selectedFinding.evidence_doc_id
                  ? "#0f766e"
                  : "#94a3b8"
          }
          linkWidth={(link: any) => (link.isRing || (selectedFinding && link.docId === selectedFinding.evidence_doc_id) ? 2.5 : 1)}
          linkLineDash={(link: any) => (link.type === "bank_transfer" ? [3, 3] : link.isRing ? [5, 5] : undefined) as any}
          cooldownTicks={100}
          onEngineStop={() => {
            if (fgRef.current) {
              fgRef.current.zoomToFit(400, 80);
            }
          }}
          {...({
            d3Force: (type: string, nativeForce: any) => {
              if (type === "charge") {
                nativeForce.strength(-600);
              }
              if (type === "link") {
                nativeForce.distance(160);
              }
              if (type === "collide") {
                nativeForce.radius(35);
              }
              return nativeForce;
            }
          } as any)}
        />

        {hoveredNode && (
          <div className="absolute bottom-3 left-3 z-10 rounded-lg border border-line bg-surface/95 px-3 py-2 text-xs shadow-md backdrop-blur">
            <span className="font-semibold text-ink">{hoveredNode.name}</span>
            <span className="ml-2 font-mono text-[11px] text-muted">{hoveredNode.gstin ?? "No GSTIN"}</span>
            <div className="mt-0.5 text-[11px] text-muted">
              {findingsForNode(hoveredNode.node_id).length} finding(s) associated · Click node to inspect
            </div>
          </div>
        )}
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-[11px] text-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-brand" aria-hidden="true" /> Company (Deccan)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-danger" aria-hidden="true" /> Circular Shell / Ring
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-warning" aria-hidden="true" /> Flagged Vendor
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-px w-5 bg-danger border-dashed" aria-hidden="true" /> Circular Trade Loop
        </span>
        <span className="ml-auto hidden text-muted sm:inline">Click any node to inspect findings</span>
      </div>
    </section>
  );
}
