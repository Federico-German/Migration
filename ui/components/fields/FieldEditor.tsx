"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/lib/api";
import { FieldRow } from "./FieldTable";

const LOOKML_TYPES = [
  "dimension",
  "measure",
  "dimension_group",
  "filter",
  "parameter",
  "unsupported",
];

interface FieldEditorProps {
  field: FieldRow;
  runId: string;
  onSaved: (name: string, newType: string) => void;
}

export function FieldEditor({ field, runId, onSaved }: FieldEditorProps) {
  const [editType, setEditType] = useState(field.lookml_type ?? "dimension");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  async function handleSave() {
    setSaving(true);
    try {
      await api.updateField(runId, field.name, { lookml_type: editType });
      setSaved(true);
      onSaved(field.name, editType);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs">
      {field.formula && (
        <div>
          <span className="text-muted-foreground">Formula: </span>
          <code className="break-all">{field.formula}</code>
        </div>
      )}
      {field.sql && (
        <div>
          <span className="text-muted-foreground">SQL: </span>
          <code className="break-all">{field.sql}</code>
        </div>
      )}
      {field.description && (
        <div className="col-span-2">
          <span className="text-muted-foreground">Description: </span>
          {field.description}
        </div>
      )}
      {field.reasoning && (
        <div className="col-span-2">
          <span className="text-muted-foreground">Reasoning: </span>
          {field.reasoning}
        </div>
      )}
      <div className="col-span-2 pt-2 flex items-center gap-3">
        <span className="text-muted-foreground shrink-0">LookML Type:</span>
        <Select value={editType} onValueChange={(v) => v && setEditType(v)}>
          <SelectTrigger className="h-7 w-40 text-xs">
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
        <Button
          size="sm"
          disabled={saving || saved}
          onClick={handleSave}
        >
          {saved ? "Saved ✓" : saving ? "Saving…" : "Save"}
        </Button>
      </div>
    </div>
  );
}
