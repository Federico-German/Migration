"use client";
import { CheckCircle2, Circle } from "lucide-react";
import { ReviewField } from "@/lib/api";
import { FieldReviewStatus } from "@/hooks/useFieldReview";
import { cn } from "@/lib/utils";

interface ReviewSidebarProps {
  fields: ReviewField[];
  selectedField: string | null;
  fieldStatuses: Record<string, FieldReviewStatus>;
  onSelect: (fieldName: string) => void;
}

export function ReviewSidebar({
  fields,
  selectedField,
  fieldStatuses,
  onSelect,
}: ReviewSidebarProps) {
  const doneCount = fields.filter((f) => fieldStatuses[f.field] === "done").length;

  return (
    <aside className="w-64 shrink-0 border-r flex flex-col">
      <div className="px-4 py-3 border-b">
        <h2 className="text-sm font-semibold">Fields to Review</h2>
        <p className="text-xs text-muted-foreground mt-0.5">
          {doneCount}/{fields.length} reviewed
        </p>
      </div>
      <ul className="flex-1 overflow-y-auto divide-y">
        {fields.map((f) => {
          const status = fieldStatuses[f.field] ?? "pending";
          const isSelected = selectedField === f.field;
          return (
            <li key={f.field}>
              <button
                onClick={() => onSelect(f.field)}
                className={cn(
                  "w-full text-left px-4 py-3 flex items-start gap-2 hover:bg-muted/50 transition-colors",
                  isSelected && "bg-muted"
                )}
              >
                <span className="mt-0.5 shrink-0">
                  {status === "done" ? (
                    <CheckCircle2 className="h-4 w-4 text-green-600" />
                  ) : (
                    <Circle className="h-4 w-4 text-muted-foreground" />
                  )}
                </span>
                <span className="flex flex-col min-w-0">
                  <span className="text-sm font-medium truncate">{f.field.split(".").pop()}</span>
                  <span className="text-xs text-muted-foreground truncate">{f.field}</span>
                  {f.confidence != null && (
                    <span className="text-xs text-muted-foreground">
                      conf: {(f.confidence * 100).toFixed(0)}%
                    </span>
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}
