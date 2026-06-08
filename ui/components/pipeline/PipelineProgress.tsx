"use client";
import { CheckCircle2, Circle, Loader2 } from "lucide-react";
import { PhaseStatus } from "@/hooks/useMigrationStream";

const PHASES = ["ingest", "analyze", "decide", "generate", "validate"];

interface PipelineProgressProps {
  phases: PhaseStatus;
}

export function PipelineProgress({ phases }: PipelineProgressProps) {
  return (
    <div className="flex items-center gap-0 w-full overflow-x-auto py-2">
      {PHASES.map((phase, i) => {
        const status = phases[phase] ?? "pending";
        return (
          <div key={phase} className="flex items-center flex-1 min-w-0">
            <div className="flex flex-col items-center gap-1 px-2">
              {status === "complete" ? (
                <CheckCircle2 className="h-6 w-6 text-green-500" />
              ) : status === "running" ? (
                <Loader2 className="h-6 w-6 text-blue-500 animate-spin" />
              ) : (
                <Circle className="h-6 w-6 text-muted-foreground" />
              )}
              <span className="text-xs capitalize text-muted-foreground">
                {phase}
              </span>
            </div>
            {i < PHASES.length - 1 && (
              <div
                className={`flex-1 h-px ${
                  status === "complete"
                    ? "bg-green-400"
                    : "bg-border"
                }`}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
