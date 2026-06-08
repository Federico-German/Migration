"use client";
import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface ReportsViewerProps {
  reports: Record<string, string>;
}

function CsvTable({ content }: { content: string }) {
  const lines = content.trim().split("\n");
  if (lines.length === 0) return null;
  const headers = lines[0].split(",").map((h) => h.trim());
  const rows = lines.slice(1).map((l) => l.split(",").map((c) => c.trim()));
  return (
    <div className="overflow-auto rounded border">
      <table className="w-full text-xs">
        <thead className="bg-muted/50 border-b">
          <tr>
            {headers.map((h) => (
              <th key={h} className="px-3 py-2 text-left font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b last:border-0">
              {row.map((cell, j) => (
                <td key={j} className="px-3 py-1.5">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ReportsViewer({ reports }: ReportsViewerProps) {
  const names = Object.keys(reports);
  const [selected, setSelected] = useState(names[0] ?? "");

  if (names.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">No reports found.</p>
    );
  }

  const content = reports[selected] ?? "";
  const isCsv = selected.endsWith(".csv");

  return (
    <div className="flex gap-4">
      <aside className="w-44 shrink-0">
        <ul className="space-y-1">
          {names.map((n) => (
            <li key={n}>
              <button
                onClick={() => setSelected(n)}
                className={`w-full text-left px-2 py-1 rounded text-xs truncate ${
                  selected === n
                    ? "bg-accent font-medium"
                    : "text-muted-foreground hover:bg-accent/50"
                }`}
              >
                {n}
              </button>
            </li>
          ))}
        </ul>
      </aside>
      <main className="flex-1 min-w-0">
        {isCsv ? (
          <CsvTable content={content} />
        ) : (
          <div className="prose prose-sm max-w-none dark:prose-invert">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {content}
            </ReactMarkdown>
          </div>
        )}
      </main>
    </div>
  );
}
