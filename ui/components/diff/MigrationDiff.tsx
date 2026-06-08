"use client";
import React, { useState } from "react";

interface TableauField {
  name: string;
  original_name?: string;
  formula?: string;
  sql?: string;
  datatype?: string;
}

interface TableauView {
  name: string;
  fields: TableauField[];
}

interface LookmlView {
  name: string;
  content: string;
}

interface MigrationDiffProps {
  model: { views?: TableauView[] };
  lookml: Record<string, string>;
}

export function MigrationDiff({ model, lookml }: MigrationDiffProps) {
  const views: TableauView[] = model?.views ?? [];
  const [selected, setSelected] = useState(views[0]?.name ?? "");
  const [hoveredField, setHoveredField] = useState<string | null>(null);

  const currentView = views.find((v) => v.name === selected);
  const lookmlKey =
    Object.keys(lookml).find((k) => k.includes(selected)) ?? "";
  const lookmlContent = lookml[lookmlKey] ?? "";

  function highlightLookml(content: string, fieldName: string): string {
    if (!fieldName) return content;
    return content.replace(
      new RegExp(`(${fieldName})`, "gi"),
      "__HIGHLIGHT_START__$1__HIGHLIGHT_END__"
    );
  }

  const processed = hoveredField
    ? highlightLookml(lookmlContent, hoveredField)
    : lookmlContent;

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <label className="text-xs text-muted-foreground">Datasource:</label>
        <select
          value={selected}
          onChange={(e) => setSelected(e.target.value)}
          className="border rounded px-2 py-1 text-xs bg-background"
        >
          {views.map((v) => (
            <option key={v.name} value={v.name}>
              {v.name}
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-4 h-[480px]">
        <div className="flex flex-col rounded border overflow-hidden">
          <div className="bg-muted/50 px-3 py-2 text-xs font-medium border-b">
            Tableau — {selected}
          </div>
          <div className="flex-1 overflow-y-auto">
            <table className="w-full text-xs">
              <thead className="bg-muted/30 border-b sticky top-0">
                <tr>
                  <th className="px-3 py-1.5 text-left">Field</th>
                  <th className="px-3 py-1.5 text-left">Type</th>
                  <th className="px-3 py-1.5 text-left">Formula/SQL</th>
                </tr>
              </thead>
              <tbody>
                {(currentView?.fields ?? []).map((f) => (
                  <tr
                    key={f.name}
                    className={`border-b hover:bg-accent/40 cursor-default ${hoveredField === f.name ? "bg-yellow-100" : ""
                      }`}
                    onMouseEnter={() => setHoveredField(f.name)}
                    onMouseLeave={() => setHoveredField(null)}
                  >
                    <td className="px-3 py-1.5 font-mono">{f.name}</td>
                    <td className="px-3 py-1.5">{f.datatype}</td>
                    <td className="px-3 py-1.5 truncate max-w-[160px]">
                      {f.formula ?? f.sql ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="flex flex-col rounded border overflow-hidden">
          <div className="bg-muted/50 px-3 py-2 text-xs font-medium border-b">
            LookML — {lookmlKey.split("/").pop() ?? "output"}
          </div>
          <div className="flex-1 overflow-auto bg-zinc-950 p-3">
            <pre className="text-xs font-mono whitespace-pre-wrap text-green-300">
              {processed.split("__HIGHLIGHT_START__").map((part, i) => {
                if (i === 0) return part;
                const [hl, rest] = part.split("__HIGHLIGHT_END__");
                return (
                  <React.Fragment key={i}>
                    <mark className="bg-yellow-300 text-black">{hl}</mark>
                    {rest}
                  </React.Fragment>
                );
              })}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
}
