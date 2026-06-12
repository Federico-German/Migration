"use client";
import { useState } from "react";
import { Node, Edge } from "@xyflow/react";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/lib/api";
import { confidenceColor } from "@/lib/graphTransform";

const LOOKML_TYPES = [
  "dimension",
  "measure",
  "dimension_group",
  "filter",
  "parameter",
  "unsupported",
];

interface DetailPanelProps {
  node: Node;
  nodes: Node[];
  edges: Edge[];
  runId: string;
  onClose: () => void;
  onFieldUpdated?: (fieldName: string, newType: string) => void;
}

function MetaRow({ label, value }: { label: string; value?: unknown }) {
  if (value === undefined || value === null || value === "") return null;
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
        {label}
      </span>
      <span className="text-xs break-all">{String(value)}</span>
    </div>
  );
}

function SectionHeader({ children }: { children: React.ReactNode }) {
  return (
    <div className="pt-2 border-t">
      <span className="text-[10px] uppercase tracking-wide text-muted-foreground font-semibold">
        {children}
      </span>
    </div>
  );
}

function FormulaBlock({ formula }: { formula: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
        Formula
      </span>
      <pre className="text-xs bg-muted rounded px-2 py-1.5 whitespace-pre-wrap break-all font-mono">
        {formula}
      </pre>
    </div>
  );
}

function ConnectionsSection({ nodeId, nodes, edges }: { nodeId: string; nodes: Node[]; edges: Edge[] }) {
  const outgoing = edges.filter((e) => e.source === nodeId);
  const incoming = edges.filter((e) => e.target === nodeId);
  if (outgoing.length === 0 && incoming.length === 0) return null;

  const labelMap = new Map(nodes.map((n) => [n.id, String(n.data?.label ?? n.id)]));
  const resolveId = (id: string) => labelMap.get(id) ?? id;

  const grouped = new Map<string, string[]>();
  for (const e of outgoing) {
    const key = e.data?.edgeType as string ?? e.id;
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key)!.push(resolveId(e.target));
  }
  for (const e of incoming) {
    const key = `←${e.data?.edgeType as string ?? e.id}`;
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key)!.push(resolveId(e.source));
  }

  const edgeLabel: Record<string, string> = {
    datasource_contains_field: "Contains fields",
    datasource_contains_hierarchy: "Contains hierarchies",
    worksheet_uses_field: "Uses fields",
    calculated_field_depends_on_field: "Depends on",
    calculated_field_depends_on_parameter: "Uses parameter",
    hierarchy_contains_field: "Drill fields",
    "←datasource_contains_field": "Contained in",
    "←datasource_contains_hierarchy": "Contained in",
    "←worksheet_uses_field": "Used by",
    "←calculated_field_depends_on_field": "Referenced by",
    "←calculated_field_depends_on_parameter": "Referenced by",
    "←hierarchy_contains_field": "In hierarchy",
    "←dashboard_contains_worksheet": "In dashboard",
    "dashboard_contains_worksheet": "Contains worksheets",
  };

  return (
    <>
      <SectionHeader>Connections</SectionHeader>
      <div className="space-y-1.5">
        {[...grouped.entries()].map(([type, ids]) => (
          <div key={type} className="flex flex-col gap-0.5">
            <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
              {edgeLabel[type] ?? type} ({ids.length})
            </span>
            {ids.length <= 5 ? (
              ids.map((id) => (
                <span key={id} className="text-xs text-foreground/80 truncate pl-1">
                  {id}
                </span>
              ))
            ) : (
              <span className="text-xs text-foreground/80 pl-1">{ids.length} items</span>
            )}
          </div>
        ))}
      </div>
    </>
  );
}

function WorkbookDetails({ d }: { d: Record<string, unknown> }) {
  return (
    <>
      <SectionHeader>Summary</SectionHeader>
      <MetaRow label="Source Type" value={d.source_type} />
      <MetaRow label="Datasources" value={d.datasource_count} />
      <MetaRow label="Worksheets" value={d.worksheet_count} />
      <MetaRow label="Dashboards" value={d.dashboard_count} />
    </>
  );
}

function DatasourceDetails({ d }: { d: Record<string, unknown> }) {
  return (
    <>
      {(d.connection_class || d.database || d.schema_name || d.table_name || d.server) && (
        <>
          <SectionHeader>Connection</SectionHeader>
          <MetaRow label="Connection" value={d.connection_class} />
          <MetaRow label="Server" value={d.server} />
          <MetaRow label="Database" value={d.database} />
          <MetaRow label="Schema" value={d.schema_name} />
          <MetaRow label="Table" value={d.table_name} />
          <MetaRow label="Source Table" value={d.source_table} />
        </>
      )}
      {d.custom_sql && (
        <>
          <SectionHeader>Custom SQL</SectionHeader>
          <pre className="text-xs bg-muted rounded px-2 py-1.5 whitespace-pre-wrap break-all font-mono">
            {String(d.custom_sql)}
          </pre>
        </>
      )}
      <SectionHeader>Stats</SectionHeader>
      <MetaRow label="Fields" value={d.field_count} />
      <MetaRow label="Hierarchies" value={d.hierarchy_count} />
    </>
  );
}

function FieldDetails({ d }: { d: Record<string, unknown> }) {
  const conf = d.confidence as number | undefined;
  return (
    <>
      <SectionHeader>Classification</SectionHeader>
      <MetaRow label="LookML Type" value={d.lookml_type} />
      <MetaRow label="Datatype" value={d.datatype} />
      <MetaRow label="Role" value={d.role} />
      <MetaRow label="Aggregation" value={d.aggregation} />
      <MetaRow label="Calculation Class" value={d.calculation_class} />
      <MetaRow label="Is Parameter" value={d.is_parameter !== undefined ? String(d.is_parameter) : undefined} />
      {conf !== undefined && (
        <>
          <div className="flex flex-col gap-0.5">
            <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
              Confidence
            </span>
            <div className="flex items-center gap-2">
              <span className={`h-2 w-2 rounded-full ${confidenceColor(conf)}`} />
              <span className="text-xs">{Math.round(conf * 100)}%</span>
            </div>
          </div>
        </>
      )}
      {d.formula && <FormulaBlock formula={String(d.formula)} />}
      {(d.migration_risk || d.needs_human_review || d.reasoning) && (
        <>
          <SectionHeader>Migration</SectionHeader>
          <MetaRow label="Migration Risk" value={d.migration_risk} />
          <MetaRow label="Needs Review" value={d.needs_human_review !== undefined ? String(d.needs_human_review) : undefined} />
          <MetaRow label="Reasoning" value={d.reasoning} />
        </>
      )}
      {d.is_parameter && (d.param_domain_type || d.param_default_value) && (
        <>
          <SectionHeader>Parameter</SectionHeader>
          <MetaRow label="Domain Type" value={d.param_domain_type} />
          <MetaRow label="Default Value" value={d.param_default_value} />
        </>
      )}
      <MetaRow label="Original Name" value={d.original_tableau_name} />
    </>
  );
}

function WorksheetDetails({ d }: { d: Record<string, unknown> }) {
  return (
    <>
      <SectionHeader>Details</SectionHeader>
      <MetaRow label="Datasource" value={d.datasource_name} />
      <MetaRow label="Mark Type" value={d.mark_type} />
      <MetaRow label="Used Fields" value={d.used_field_count} />
    </>
  );
}

function DashboardDetails({ d }: { d: Record<string, unknown> }) {
  const names = d.worksheet_names as string[] | undefined;
  return (
    <>
      <SectionHeader>Worksheets</SectionHeader>
      <MetaRow label="Count" value={d.worksheet_count} />
      {names && names.length > 0 && (
        <div className="flex flex-col gap-0.5">
          <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
            Names
          </span>
          {names.map((n) => (
            <span key={n} className="text-xs pl-1 text-foreground/80 truncate">{n}</span>
          ))}
        </div>
      )}
    </>
  );
}

function HierarchyDetails({ d }: { d: Record<string, unknown> }) {
  const names = d.field_names as string[] | undefined;
  return (
    <>
      <SectionHeader>Drill Path</SectionHeader>
      {names && names.length > 0 ? (
        <div className="flex flex-col gap-0.5">
          {names.map((n, i) => (
            <span key={n} className="text-xs pl-1 text-foreground/80">
              {i + 1}. {n}
            </span>
          ))}
        </div>
      ) : (
        <span className="text-xs text-muted-foreground">No fields</span>
      )}
    </>
  );
}

export function DetailPanel({
  node,
  nodes,
  edges,
  runId,
  onClose,
  onFieldUpdated,
}: DetailPanelProps) {
  const d = node.data as Record<string, unknown>;
  const nodeType = d.nodeType as string | undefined;
  const isField = nodeType === "field";
  const [editType, setEditType] = useState(
    (d.lookml_type as string) ?? "dimension"
  );
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  async function handleSave() {
    setSaving(true);
    try {
      await api.updateField(runId, node.id, { lookml_type: editType });
      setSaved(true);
      onFieldUpdated?.(node.id, editType);
    } finally {
      setSaving(false);
    }
  }

  function handleCancel() {
    setEditType((d.lookml_type as string) ?? "dimension");
    setSaved(false);
  }

  return (
    <div className="absolute right-0 top-0 h-full w-72 bg-background border-l shadow-lg z-10 flex flex-col overflow-y-auto">
      <div className="flex items-center justify-between px-4 py-3 border-b">
        <span className="font-semibold text-sm truncate">{String(d.label ?? node.id)}</span>
        <button onClick={onClose} className="text-muted-foreground hover:text-foreground">
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className="px-4 py-3 space-y-3 flex-1">
        <MetaRow label="Type" value={nodeType} />

        {nodeType === "workbook" && <WorkbookDetails d={d} />}
        {nodeType === "datasource" && <DatasourceDetails d={d} />}
        {nodeType === "field" && <FieldDetails d={d} />}
        {nodeType === "worksheet" && <WorksheetDetails d={d} />}
        {nodeType === "dashboard" && <DashboardDetails d={d} />}
        {nodeType === "hierarchy" && <HierarchyDetails d={d} />}

        <ConnectionsSection nodeId={node.id} nodes={nodes} edges={edges} />

        {isField && (
          <div className="pt-2 border-t space-y-2">
            <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
              Edit Classification
            </span>
            <Select value={editType} onValueChange={(v) => v && setEditType(v)}>
              <SelectTrigger className="h-8 text-xs">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {LOOKML_TYPES.map((t) => (
                  <SelectItem key={t} value={t}>
                    {t}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <div className="flex gap-2">
              <Button
                size="sm"
                className="flex-1"
                disabled={saving || saved}
                onClick={handleSave}
              >
                {saved ? "Saved ✓" : saving ? "Saving…" : "Save"}
              </Button>
              <Button
                size="sm"
                variant="outline"
                className="flex-1"
                onClick={handleCancel}
              >
                Cancel
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
