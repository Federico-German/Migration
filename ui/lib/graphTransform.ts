/**
 * Convert semantic_graph.json → React Flow nodes + edges.
 * ELK layout positions are computed separately; here we produce
 * flat arrays with initial positions that ELK will override.
 */
import { Node, Edge } from "@xyflow/react";

export interface GraphNode {
  id: string;
  type: string;
  label: string;
  metadata?: Record<string, unknown>;
}

export interface GraphEdge {
  id?: string;
  source: string;
  target: string;
  type: string;
}

export interface SemanticGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface EnrichedField {
  name: string;
  confidence?: number;
  lookml_type?: string;
  needs_human_review?: boolean;
}

function nodeTypeToFlowType(type: string): string {
  const map: Record<string, string> = {
    workbook: "workbookNode",
    datasource: "datasourceNode",
    field: "fieldNode",
    worksheet: "worksheetNode",
    dashboard: "dashboardNode",
    hierarchy: "hierarchyNode",
  };
  return map[type] ?? "default";
}

export function confidenceColor(confidence?: number): string {
  if (confidence === undefined) return "bg-gray-200";
  if (confidence >= 0.85) return "bg-green-400";
  if (confidence >= 0.6) return "bg-amber-400";
  return "bg-red-400";
}

export function transformGraph(
  graph: SemanticGraph,
  enriched: EnrichedField[] = []
): { nodes: Node[]; edges: Edge[] } {
  const enrichedMap = new Map(enriched.map((f) => [f.name, f]));

  const nodes: Node[] = graph.nodes.map((n, i) => {
    const enrichedData = enrichedMap.get(n.id) ?? {};
    return {
      id: n.id,
      type: nodeTypeToFlowType(n.type),
      position: { x: (i % 8) * 200, y: Math.floor(i / 8) * 120 },
      data: {
        label: n.label,
        nodeType: n.type,
        ...(n.metadata ?? {}),
        ...enrichedData,
      },
    };
  });

  const edges: Edge[] = graph.edges.map((e) => ({
    id: e.id ?? `${e.source}__${e.type}__${e.target}`,
    source: e.source,
    target: e.target,
    data: { edgeType: e.type },
    style:
      e.type === "datasource_contains_field"
        ? { strokeDasharray: "0" }
        : e.type.includes("depends")
          ? { strokeDasharray: "4 2" }
          : { strokeDasharray: "2 2" },
  }));

  return { nodes, edges };
}
