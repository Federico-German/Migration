"use client";
import { FieldContext as FieldContextData } from "@/lib/api";

interface FieldContextProps {
  context: FieldContextData;
}

const RISK_COLORS: Record<string, string> = {
  high: "text-red-600 bg-red-50 border-red-200",
  medium: "text-amber-600 bg-amber-50 border-amber-200",
  low: "text-green-600 bg-green-50 border-green-200",
};

export function FieldContext({ context }: FieldContextProps) {
  const riskColor = context.migration_risk
    ? (RISK_COLORS[context.migration_risk] ?? "text-muted-foreground bg-muted border-border")
    : null;

  return (
    <div className="space-y-3 text-sm">
      <div className="flex items-center gap-3 flex-wrap">
        <div>
          <span className="text-xs text-muted-foreground">Type</span>
          <p className="font-mono text-xs">{context.lookml_type ?? "—"}</p>
        </div>
        <div>
          <span className="text-xs text-muted-foreground">Confidence</span>
          <p className="font-mono text-xs">
            {context.confidence != null
              ? `${(context.confidence * 100).toFixed(0)}%`
              : "—"}
          </p>
        </div>
        {riskColor && (
          <div>
            <span className="text-xs text-muted-foreground">Risk</span>
            <p
              className={`text-xs px-1.5 py-0.5 rounded border inline-block ${riskColor}`}
            >
              {context.migration_risk}
            </p>
          </div>
        )}
      </div>

      {context.formula && (
        <div>
          <p className="text-xs text-muted-foreground mb-1">Tableau Formula</p>
          <pre className="bg-muted rounded px-3 py-2 text-xs font-mono whitespace-pre-wrap break-all">
            {context.formula}
          </pre>
        </div>
      )}

      {context.sql && (
        <div>
          <p className="text-xs text-muted-foreground mb-1">Generated SQL</p>
          <pre className="bg-muted rounded px-3 py-2 text-xs font-mono whitespace-pre-wrap break-all">
            {context.sql}
          </pre>
        </div>
      )}

      {context.reasoning && (
        <div>
          <p className="text-xs text-muted-foreground mb-1">Reasoning</p>
          <p className="text-xs text-muted-foreground italic">{context.reasoning}</p>
        </div>
      )}
    </div>
  );
}
