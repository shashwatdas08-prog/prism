"use client";

import { useEffect, useRef, useState, useMemo, useCallback } from "react";
import dynamic from "next/dynamic";
import { GraphPayload, ForensicFinding, GraphNode, GraphEdge } from "@/types/api";

const ForceGraph2D = dynamic(
  () => import("react-force-graph-2d").then(m => m.default),
  { ssr: false }
);

interface ForensicGraphProps {
  payload: GraphPayload;
  onFocusNode: (finding: ForensicFinding) => void;
}

export function ForensicGraph({ payload, onFocusNode }: ForensicGraphProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const graphRef = useRef<any>(null);
  const [filter, setFilter] = useState<"all" | "rings" | "itc">("all");
  const [highlightedFinding, setHighlightedFinding] = useState<ForensicFinding | null>(null);

  // Build numeric ID map for force graph
  const idMap = useMemo(() => {
    const map = new Map<string, number>();
    payload.nodes.forEach((n, i) => map.set(n.node_id, i));
    return map;
  }, [payload.nodes]);

  // Compute filter sets (numeric IDs)
  const { ringNodes, ringEdges, itcNodes, itcEdges } = useMemo(() => {
    const ringNodes = new Set<number>();
    const ringEdges = new Set<string>();
    const itcNodes = new Set<number>();
    const itcEdges = new Set<string>();

    for (const finding of payload.findings) {
      if (finding.category === "circular_trading") {
        finding.involved_node_ids.forEach(id => ringNodes.add(idMap.get(id)!));
        for (let i = 0; i < finding.involved_node_ids.length; i++) {
          const u = idMap.get(finding.involved_node_ids[i])!;
          const v = idMap.get(finding.involved_node_ids[(i + 1) % finding.involved_node_ids.length])!;
          ringEdges.add(`${u}->${v}`);
          ringEdges.add(`${v}->${u}`);
        }
      }
      if (finding.category === "hsn_overcharge" || finding.category === "blocked_itc_missing_gstr2b" || finding.category === "cancelled_gstin") {
        finding.involved_node_ids.forEach(id => itcNodes.add(idMap.get(id)!));
        for (const edge of payload.edges) {
          const s = idMap.get(edge.source);
          const t = idMap.get(edge.target);
          if (s !== undefined && t !== undefined && (itcNodes.has(s) || itcNodes.has(t))) {
            itcEdges.add(`${s}->${t}`);
          }
        }
      }
    }

    return { ringNodes, ringEdges, itcNodes, itcEdges };
  }, [payload.findings, payload.edges]);

  // Filter nodes/edges
  const filteredNodes = useMemo(() => {
    if (filter === "all") return payload.nodes;
    if (filter === "rings") return payload.nodes.filter(n => ringNodes.has(idMap.get(n.node_id)!));
    if (filter === "itc") return payload.nodes.filter(n => itcNodes.has(idMap.get(n.node_id)!));
    return payload.nodes;
  }, [filter, payload.nodes, ringNodes, itcNodes]);

  const filteredEdges = useMemo(() => {
    if (filter === "all") return payload.edges;
    if (filter === "rings") return payload.edges.filter(e => ringEdges.has(`${idMap.get(e.source)}->${idMap.get(e.target)}`));
    if (filter === "itc") return payload.edges.filter(e => itcEdges.has(`${idMap.get(e.source)}->${idMap.get(e.target)}`));
    return payload.edges;
  }, [filter, payload.edges, ringEdges, itcEdges]);

  // Handle graph ready
  const onGraphLoad = useCallback((graph: any) => {
    graphRef.current = graph;
    graph.centerAt();
    graph.zoom(0.8, 500);
  }, []);

  // Handle node click
  const onNodeClick = useCallback((node: any) => {
    const originalId = Array.from(idMap.entries()).find(([_, v]) => v === node.id)?.[0];
    if (!originalId) return;
    const finding = payload.findings.find(f => f.involved_node_ids.includes(originalId));
    if (finding) {
      setHighlightedFinding(finding);
      onFocusNode(finding);
    }
  }, [payload.findings, idMap, onFocusNode]);

  // Graph data with proper types to satisfy ForceGraph2D
  const graphData = useMemo(() => ({
    nodes: payload.nodes.map((n, i) => ({
      id: i,
      name: n.name,
      node_type: n.node_type,
      gstin: n.gstin,
      color: n.node_type === "company" ? 0x2563EB : 0x64748B,
      val: n.node_type === "company" ? 15 : 10,
      __id: i,
    })),
    links: payload.edges.map(e => ({
      source: idMap.get(e.source)!,
      target: idMap.get(e.target)!,
      edge_type: e.edge_type,
      color: 0x334155,
      width: e.edge_type === "invoice" ? 1.5 : 1,
    })),
  }), [payload.nodes, payload.edges, idMap]);

  return (
    <div className="rounded-2xl bg-white border border-card-border p-4 h-[600px]">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-slate-900">Financial Knowledge Graph</h3>
        <div className="flex items-center gap-2">
          <label className="text-xs text-slate-500">Filter:</label>
          <select
            value={filter}
            onChange={e => setFilter(e.target.value as any)}
            className="rounded-lg bg-white border border-card-border px-3 py-1 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-cobalt-500"
          >
            <option value="all">All Entities</option>
            <option value="rings">Fraud Rings Only</option>
            <option value="itc">Tax &amp; ITC Leakage Only</option>
          </select>
        </div>
      </div>
      <div ref={containerRef} className="w-full h-[520px] rounded-lg bg-graph-bg" style={{ width: "100%", height: "100%" }}>
        {ForceGraph2D && (
          <ForceGraph2D
            graphData={graphData}
            nodeId="id"
            nodeLabel="name"
            linkSource="source"
            linkTarget="target"
            linkWidth={1}
            linkDirectionalArrowLength={4}
            linkDirectionalArrowRelPos={0.5}
            onNodeClick={onNodeClick}
            onEngineTick={() => {}}
            onEngineStop={() => {}}
            nodeRelSize={4}
            enableNodeDrag={true}
            enablePointerInteraction={true}
            backgroundColor="#FAFBFD"
            height={520}
            width={containerRef.current?.offsetWidth ?? 800}
            />
        )}
      </div>
      <div className="mt-3 text-xs text-slate-500 flex items-center gap-4 flex-wrap">
        <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-cobalt-600"></span> Company</span>
        <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-slate-500"></span> Vendor</span>
        <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-crimson-500"></span> Ring Node</span>
        <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-amber-500"></span> ITC Flag</span>
      </div>
    </div>
  );
}