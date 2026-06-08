"use client";
import { Handle, Position, NodeProps } from "@xyflow/react";
import { confidenceColor } from "@/lib/graphTransform";

function NodeShell({
  color,
  children,
}: {
  color: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={`rounded border shadow-sm text-xs px-2 py-1.5 bg-white min-w-[100px] max-w-[180px] ${color}`}
    >
      {children}
      <Handle type="target" position={Position.Top} className="!w-2 !h-2" />
      <Handle type="source" position={Position.Bottom} className="!w-2 !h-2" />
    </div>
  );
}

export function WorkbookNode({ data }: NodeProps) {
  return (
    <NodeShell color="border-blue-400">
      <div className="font-semibold text-blue-700 truncate">
        📓 {String(data.label ?? "")}
      </div>
    </NodeShell>
  );
}

export function DatasourceNode({ data }: NodeProps) {
  return (
    <NodeShell color="border-purple-400">
      <div className="font-semibold text-purple-700 truncate">
        🗄️ {String(data.label ?? "")}
      </div>
    </NodeShell>
  );
}

export function FieldNode({ data }: NodeProps) {
  const conf = data.confidence as number | undefined;
  const dot = confidenceColor(conf);
  return (
    <NodeShell color="border-gray-300">
      <div className="flex items-center gap-1.5">
        <span className={`h-2 w-2 rounded-full shrink-0 ${dot}`} />
        <span className="truncate">{String(data.label ?? "")}</span>
      </div>
      {(data.lookml_type as string | undefined) && (
        <div className="text-[10px] text-muted-foreground mt-0.5">
          {String(data.lookml_type as string)}
        </div>
      )}
    </NodeShell>
  );
}

export function WorksheetNode({ data }: NodeProps) {
  return (
    <NodeShell color="border-emerald-400">
      <div className="font-medium text-emerald-700 truncate">
        📊 {String(data.label ?? "")}
      </div>
    </NodeShell>
  );
}

export function DashboardNode({ data }: NodeProps) {
  return (
    <NodeShell color="border-orange-400">
      <div className="font-medium text-orange-700 truncate">
        📋 {String(data.label ?? "")}
      </div>
    </NodeShell>
  );
}

export function HierarchyNode({ data }: NodeProps) {
  return (
    <NodeShell color="border-teal-300">
      <div className="text-teal-700 truncate">
        🔗 {String(data.label ?? "")}
      </div>
    </NodeShell>
  );
}

export const nodeTypes = {
  workbookNode: WorkbookNode,
  datasourceNode: DatasourceNode,
  fieldNode: FieldNode,
  worksheetNode: WorksheetNode,
  dashboardNode: DashboardNode,
  hierarchyNode: HierarchyNode,
};
