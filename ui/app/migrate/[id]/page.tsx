"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { PipelineProgress } from "@/components/pipeline/PipelineProgress";
import { LiveLog } from "@/components/pipeline/LiveLog";
import { DecisionCard } from "@/components/pipeline/DecisionCard";
import { useMigrationStream } from "@/hooks/useMigrationStream";
import { api } from "@/lib/api";
import { AlertCircle, CheckCircle2, WifiOff } from "lucide-react";

interface PageProps {
  params: Promise<{ id: string }>;
}

export default function MonitorPage({ params }: PageProps) {
  const { id } = use(params);
  const { phases, logs, pendingDecisions, connected, done, error, reviewSummary } =
    useMigrationStream(id);
  const [resolvedFields, setResolvedFields] = useState<Set<string>>(
    new Set()
  );
  const [workbookName, setWorkbookName] = useState<string | null>(null);

  useEffect(() => {
    api.listMigrations().then((runs) => {
      const run = runs.find((r) => r.id === id);
      if (run?.workbook_name) setWorkbookName(run.workbook_name);
    }).catch(() => { });
  }, [id]);

  function handleResolved(field: string) {
    setResolvedFields((prev) => new Set([...prev, field]));
  }

  const activePending = pendingDecisions.filter(
    (d) => !resolvedFields.has(d.field)
  );

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b px-6 py-4 flex items-center justify-between">
        <div>
          <Link href="/" className="text-sm text-muted-foreground hover:underline">
            ← Dashboard
          </Link>
          <h1 className="text-lg font-semibold mt-1 truncate">
            {workbookName ?? id}
          </h1>
          {workbookName && (
            <p className="text-xs text-muted-foreground font-mono truncate">{id}</p>
          )}
        </div>
        <div className="flex items-center gap-2 text-sm">
          {connected ? (
            <span className="flex items-center gap-1 text-green-600">
              <span className="h-2 w-2 rounded-full bg-green-500 animate-pulse" />
              Live
            </span>
          ) : (
            <span className="flex items-center gap-1 text-muted-foreground">
              <WifiOff className="h-4 w-4" />
              Reconnecting…
            </span>
          )}
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-6 py-8 space-y-6">
        {error && (
          <div className="flex items-center gap-2 rounded border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}

        {done && (
          <div className="rounded border border-green-300 bg-green-50 px-4 py-3 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-green-700 text-sm">
                <CheckCircle2 className="h-5 w-5" />
                Migration complete!
              </div>
              <Link
                href={`/explore/${id}`}
                className="text-sm font-medium text-green-700 underline"
              >
                View Results →
              </Link>
            </div>
            {reviewSummary && reviewSummary.needs_review > 0 && (
              <div className="flex items-center justify-between border-t border-green-200 pt-2">
                <p className="text-xs text-green-700">
                  {reviewSummary.auto_translated}/{reviewSummary.total_fields} fields auto-translated —{" "}
                  <span className="font-medium">{reviewSummary.needs_review} need review</span>
                </p>
                <Link
                  href={`/migrate/${id}/review`}
                  className="text-xs font-medium text-green-700 underline"
                >
                  Review Fields →
                </Link>
              </div>
            )}
          </div>
        )}

        <section>
          <h2 className="text-sm font-medium mb-3">Pipeline Progress</h2>
          <PipelineProgress phases={phases} />
        </section>

        {activePending.length > 0 && (
          <section>
            <h2 className="text-sm font-medium mb-3">
              Pending Decisions ({activePending.length})
            </h2>
            <div className="space-y-3">
              {activePending.map((d) => (
                <DecisionCard
                  key={d.field}
                  runId={id}
                  decision={d}
                  onResolved={handleResolved}
                />
              ))}
            </div>
          </section>
        )}

        <section>
          <h2 className="text-sm font-medium mb-2">Live Log</h2>
          <LiveLog entries={logs} />
        </section>
      </main>
    </div>
  );
}
