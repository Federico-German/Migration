"use client";
import {
  BaseEdge,
  EdgeProps,
  getStraightPath,
} from "@xyflow/react";

function edgeStyle(edgeType?: string): React.CSSProperties {
  if (!edgeType) return {};
  if (edgeType === "datasource_contains_field") {
    return { stroke: "#6366f1", strokeWidth: 1.5 };
  }
  if (edgeType.includes("depends")) {
    return { stroke: "#f59e0b", strokeWidth: 1.5, strokeDasharray: "4 2" };
  }
  if (edgeType.includes("uses")) {
    return { stroke: "#22c55e", strokeWidth: 1, strokeDasharray: "2 2" };
  }
  return { stroke: "#94a3b8", strokeWidth: 1 };
}

export function SemanticEdge({
  sourceX,
  sourceY,
  targetX,
  targetY,
  data,
}: EdgeProps) {
  const [edgePath] = getStraightPath({
    sourceX,
    sourceY,
    targetX,
    targetY,
  });
  return (
    <BaseEdge
      path={edgePath}
      style={edgeStyle(data?.edgeType as string | undefined)}
    />
  );
}

export const edgeTypes = {
  semanticEdge: SemanticEdge,
};
