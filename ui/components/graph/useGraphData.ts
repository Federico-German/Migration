"use client";
import { useEffect, useState } from "react";
import { Node, Edge } from "@xyflow/react";
import { api } from "@/lib/api";
import { transformGraph, SemanticGraph, EnrichedField } from "@/lib/graphTransform";

interface GraphDataState {
  nodes: Node[];
  edges: Edge[];
  loading: boolean;
  error: string | null;
}

export function useGraphData(runId: string): GraphDataState {
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) return;
    setLoading(true);
    Promise.all([api.getGraph(runId), api.getModel(runId)])
      .then(([graphRaw, modelRaw]) => {
        const graph = graphRaw as SemanticGraph;
        const model = modelRaw as { views?: { fields?: EnrichedField[] }[] };
        const enriched: EnrichedField[] = (model?.views ?? []).flatMap(
          (v) => v.fields ?? []
        );
        const { nodes: n, edges: e } = transformGraph(graph, enriched);
        setNodes(n);
        setEdges(e);
      })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [runId]);

  return { nodes, edges, loading, error };
}
