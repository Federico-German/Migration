"use client";
import React, { useState } from "react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { FieldEditor } from "./FieldEditor";
import { confidenceColor } from "@/lib/graphTransform";

export interface FieldRow {
  name: string;
  original_name?: string;
  lookml_type?: string;
  datatype?: string;
  confidence?: number;
  migration_risk?: string;
  needs_human_review?: boolean;
  formula?: string;
  sql?: string;
  description?: string;
  reasoning?: string;
}

type SortKey = keyof FieldRow;

interface FieldTableProps {
  fields: FieldRow[];
  runId: string;
  onFieldUpdated: (name: string, newType: string) => void;
  overriddenFields?: Set<string>;
}

export function FieldTable({ fields, runId, onFieldUpdated, overriddenFields }: FieldTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>("name");
  const [sortAsc, setSortAsc] = useState(true);
  const [typeFilter, setTypeFilter] = useState("all");
  const [reviewOnly, setReviewOnly] = useState(false);
  const [expandedRow, setExpandedRow] = useState<string | null>(null);

  function handleSort(key: SortKey) {
    if (sortKey === key) setSortAsc((a) => !a);
    else { setSortKey(key); setSortAsc(true); }
  }

  const filtered = fields
    .filter((f) => typeFilter === "all" || f.lookml_type === typeFilter)
    .filter((f) => !reviewOnly || f.needs_human_review);

  const sorted = [...filtered].sort((a, b) => {
    const av = a[sortKey] ?? "";
    const bv = b[sortKey] ?? "";
    const cmp = String(av).localeCompare(String(bv));
    return sortAsc ? cmp : -cmp;
  });

  const types = Array.from(new Set(fields.map((f) => f.lookml_type ?? ""))).filter(Boolean);

  function SortHeader({ k, label }: { k: SortKey; label: string }) {
    return (
      <th
        className="px-3 py-2 text-left text-xs font-medium cursor-pointer select-none hover:bg-muted/50"
        onClick={() => handleSort(k)}
      >
        {label}
        {sortKey === k && (sortAsc ? " ↑" : " ↓")}
      </th>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex gap-3 items-center text-xs flex-wrap">
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="border rounded px-2 py-1 bg-background text-xs"
        >
          <option value="all">All types</option>
          {types.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <label className="flex items-center gap-1 cursor-pointer">
          <input
            type="checkbox"
            checked={reviewOnly}
            onChange={(e) => setReviewOnly(e.target.checked)}
          />
          Needs Review Only
        </label>
        <span className="text-muted-foreground">{sorted.length} fields</span>
      </div>

      <div className="rounded border overflow-auto">
        <table className="w-full text-xs">
          <thead className="bg-muted/50 border-b">
            <tr>
              <SortHeader k="name" label="Name" />
              <SortHeader k="original_name" label="Original" />
              <SortHeader k="lookml_type" label="LookML Type" />
              <SortHeader k="datatype" label="Datatype" />
              <SortHeader k="confidence" label="Confidence" />
              <SortHeader k="migration_risk" label="Risk" />
              <th className="px-3 py-2 text-left text-xs font-medium min-w-[120px]">Review</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((f, idx) => (
              <React.Fragment key={`${idx}__${f.name}`}>
                <tr
                  className="border-b hover:bg-muted/30 cursor-pointer"
                  onClick={() =>
                    setExpandedRow(expandedRow === f.name ? null : f.name)
                  }
                >
                  <td className="px-3 py-2 font-mono">{f.name}</td>
                  <td className="px-3 py-2 text-muted-foreground">{f.original_name}</td>
                  <td className="px-3 py-2">
                    <Badge variant="outline">{f.lookml_type}</Badge>
                  </td>
                  <td className="px-3 py-2">{f.datatype}</td>
                  <td className="px-3 py-2">
                    {f.confidence !== undefined && (
                      <span className="flex items-center gap-1">
                        <span className={`h-2 w-2 rounded-full ${confidenceColor(f.confidence)}`} />
                        {Math.round(f.confidence * 100)}%
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2">{f.migration_risk}</td>
                  <td className="px-3 py-2 min-w-[120px]">
                    <div className="flex flex-col gap-1">
                      {f.needs_human_review && (
                        <Link
                          href={`/migrate/${runId}/review`}
                          onClick={(e) => e.stopPropagation()}
                        >
                          <Badge variant="destructive" className="cursor-pointer hover:opacity-80">
                            Review
                          </Badge>
                        </Link>
                      )}
                      {overriddenFields && (overriddenFields.has(f.name) || [...overriddenFields].some((k) => k.endsWith(`.${f.name}`))) && (
                        <Badge variant="outline" className="border-blue-400 text-blue-600 bg-blue-50 whitespace-nowrap">
                          ✎ Edited
                        </Badge>
                      )}
                    </div>
                  </td>
                </tr>
                {expandedRow === f.name && idx !== undefined && (
                  <tr>
                    <td colSpan={7} className="px-3 py-2 bg-muted/20">
                      <FieldEditor
                        field={f}
                        runId={runId}
                        onSaved={onFieldUpdated}
                      />
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
