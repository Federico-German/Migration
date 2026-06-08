"use client";
import { useState } from "react";
import { Node } from "@xyflow/react";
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

export function DetailPanel({
  node,
  runId,
  onClose,
  onFieldUpdated,
}: DetailPanelProps) {
  const d = node.data as Record<string, unknown>;
  const isField = d.nodeType === "field";
  const [editType, setEditType] = useState(
    (d.lookml_type as string) ?? "dimension"
  );
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const conf = d.confidence as number | undefined;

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
        <MetaRow label="Type" value={d.nodeType} />
        {conf !== undefined && (
          <div className="flex flex-col gap-0.5">
            <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
              Confidence
            </span>
            <div className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full ${confidenceColor(conf)}`}
              />
              <span className="text-xs">{Math.round(conf * 100)}%</span>
            </div>
          </div>
        )}
        <MetaRow label="LookML Type" value={d.lookml_type} />
        <MetaRow label="Datatype" value={d.datatype} />
        <MetaRow label="SQL" value={d.sql} />
        <MetaRow label="Formula" value={d.formula} />
        <MetaRow label="Label" value={d.label_value} />
        <MetaRow label="Description" value={d.description} />
        <MetaRow label="Migration Risk" value={d.migration_risk} />
        <MetaRow label="Needs Review" value={d.needs_human_review} />
        <MetaRow label="Reasoning" value={d.reasoning} />
        <MetaRow label="Connection" value={d.connection_class} />
        <MetaRow label="Database" value={d.database} />
        <MetaRow label="Schema" value={d.schema_name} />
        <MetaRow label="Table" value={d.table_name} />
        <MetaRow label="Field Count" value={d.field_count} />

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
