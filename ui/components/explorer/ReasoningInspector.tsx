"use client";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { confidenceColor } from "@/lib/graphTransform";

export interface ReasoningRecord {
  field?: string;
  view?: string;
  confidence?: number;
  reasoning_chain?: string;
  alternatives_considered?: string[];
  token_usage?: { prompt_tokens?: number; completion_tokens?: number; total_tokens?: number };
  [key: string]: unknown;
}

interface ReasoningInspectorProps {
  records: ReasoningRecord[];
}

export function ReasoningInspector({ records }: ReasoningInspectorProps) {
  const [expanded, setExpanded] = useState<number | null>(null);

  if (records.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No reasoning records found.
      </p>
    );
  }

  return (
    <div className="space-y-2">
      {records.map((r, i) => {
        const conf = r.confidence;
        const isOpen = expanded === i;
        return (
          <div key={i} className="rounded border overflow-hidden">
            <button
              className="w-full flex items-center justify-between px-3 py-2 text-xs hover:bg-muted/40 text-left"
              onClick={() => setExpanded(isOpen ? null : i)}
            >
              <div className="flex items-center gap-2 min-w-0">
                {conf !== undefined && (
                  <span className={`h-2 w-2 rounded-full shrink-0 ${confidenceColor(conf)}`} />
                )}
                <span className="font-mono truncate">
                  {r.field ?? r.view ?? `Record ${i + 1}`}
                </span>
              </div>
              <div className="flex items-center gap-2 shrink-0 ml-2">
                {conf !== undefined && (
                  <Badge variant="outline" className="text-[10px] py-0">
                    {Math.round(conf * 100)}%
                  </Badge>
                )}
                <span className="text-muted-foreground">{isOpen ? "▲" : "▼"}</span>
              </div>
            </button>
            {isOpen && (
              <div className="px-3 py-3 border-t bg-muted/20 space-y-2 text-xs">
                {r.reasoning_chain && (
                  <div>
                    <p className="text-muted-foreground font-medium mb-1">Reasoning</p>
                    <p className="whitespace-pre-wrap">{r.reasoning_chain}</p>
                  </div>
                )}
                {r.alternatives_considered && r.alternatives_considered.length > 0 && (
                  <div>
                    <p className="text-muted-foreground font-medium mb-1">Alternatives Considered</p>
                    <ul className="list-disc list-inside space-y-0.5">
                      {r.alternatives_considered.map((a, j) => (
                        <li key={j}>{a}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {r.token_usage && (
                  <div className="text-muted-foreground">
                    Tokens — prompt: {r.token_usage.prompt_tokens ?? "—"},
                    completion: {r.token_usage.completion_tokens ?? "—"},
                    total: {r.token_usage.total_tokens ?? "—"}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
