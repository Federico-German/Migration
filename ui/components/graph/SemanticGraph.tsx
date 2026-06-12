"use client";
import { useCallback, useEffect, useState } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  Node,
  Edge,
  NodeMouseHandler,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { nodeTypes } from "./nodes";
import { edgeTypes } from "./edges";
import { GraphControls, LayoutMode } from "./GraphControls";
import { DetailPanel } from "./DetailPanel";
import { useGraphData } from "./useGraphData";

interface SemanticGraphProps {
  runId: string;
}

export function SemanticGraph({ runId }: SemanticGraphProps) {
  const { nodes: initialNodes, edges: initialEdges, loading, error } =
    useGraphData(runId);

  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  const [hiddenTypes, setHiddenTypes] = useState<Set<string>>(new Set());
  const [edgeFilter, setEdgeFilter] = useState("all");
  const [layout, setLayout] = useState<LayoutMode>("elk");
  const [search, setSearch] = useState("");
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);

  useEffect(() => {
    if (initialNodes.length > 0) {
      setNodes(initialNodes);
    }
  }, [initialNodes, setNodes]);

  useEffect(() => {
    if (initialEdges.length > 0) {
      setEdges(initialEdges);
    }
  }, [initialEdges, setEdges]);

  const toggleType = useCallback((type: string) => {
    setHiddenTypes((prev) => {
      const next = new Set(prev);
      if (next.has(type)) next.delete(type);
      else next.add(type);
      return next;
    });
  }, []);

  const visibleNodes = nodes
    .filter((n) => {
      const nodeType = (n.data.nodeType as string) ?? "";
      if (hiddenTypes.has(nodeType)) return false;
      if (search) {
        const label = String(n.data.label ?? n.id).toLowerCase();
        return label.includes(search.toLowerCase());
      }
      return true;
    })
    .map((n) => ({
      ...n,
      className: search && String(n.data.label ?? n.id)
        .toLowerCase()
        .includes(search.toLowerCase())
        ? "ring-2 ring-yellow-400"
        : "",
    }));

  const hiddenIds = new Set(
    nodes
      .filter((n) => hiddenTypes.has((n.data.nodeType as string) ?? ""))
      .map((n) => n.id)
  );

  const visibleEdges = edges.filter((e) => {
    if (hiddenIds.has(e.source) || hiddenIds.has(e.target)) return false;
    if (edgeFilter === "all") return true;
    const et = (e.data?.edgeType as string) ?? "";
    if (edgeFilter === "containment") return et.includes("contains");
    if (edgeFilter === "dependencies") return et.includes("depends");
    if (edgeFilter === "usage") return et.includes("uses");
    return true;
  });

  const onNodeClick: NodeMouseHandler = useCallback((_evt, node) => {
    setSelectedNode(node);
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-muted-foreground text-sm">
        Loading graph…
      </div>
    );
  }
  if (error) {
    return (
      <div className="flex items-center justify-center h-full text-destructive text-sm">
        {error}
      </div>
    );
  }

  return (
    <div className="relative flex flex-col h-full">
      <GraphControls
        hiddenTypes={hiddenTypes}
        onToggleType={toggleType}
        edgeFilter={edgeFilter}
        onEdgeFilter={setEdgeFilter}
        layout={layout}
        onLayout={setLayout}
        search={search}
        onSearch={setSearch}
      />
      <div className="flex-1 relative">
        <ReactFlow
          nodes={visibleNodes}
          edges={visibleEdges}
          nodeTypes={nodeTypes}
          edgeTypes={edgeTypes}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={onNodeClick}
          onPaneClick={() => setSelectedNode(null)}
          fitView
        >
          <Background />
          <Controls />
          <MiniMap />
        </ReactFlow>
        {selectedNode && (
          <DetailPanel
            node={selectedNode}
            nodes={visibleNodes}
            edges={visibleEdges}
            runId={runId}
            onClose={() => setSelectedNode(null)}
            onFieldUpdated={(field, type) => {
              setNodes((ns) =>
                ns.map((n) =>
                  n.id === field
                    ? { ...n, data: { ...n.data, lookml_type: type } }
                    : n
                )
              );
            }}
          />
        )}
      </div>
    </div>
  );
}
