"use client";
import { useRouter } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { UploadDialog } from "@/components/dashboard/UploadDialog";
import { useMigrationList } from "@/hooks/useMigration";
import { RunSummary } from "@/lib/api";

function statusVariant(
  status: RunSummary["status"]
): "default" | "secondary" | "destructive" | "outline" {
  if (status === "complete") return "default";
  if (status === "running") return "secondary";
  if (status === "paused") return "outline";
  return "destructive";
}

function RunCard({ run }: { run: RunSummary }) {
  const router = useRouter();
  const dest =
    run.status === "complete" || run.status === "unknown"
      ? `/explore/${run.id}`
      : `/migrate/${run.id}`;

  return (
    <Card
      className="cursor-pointer hover:shadow-md transition-shadow"
      onClick={() => router.push(dest)}
    >
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <div className="min-w-0 flex-1 mr-2">
            <CardTitle className="text-base truncate">
              {run.workbook_name ?? run.id}
            </CardTitle>
            {run.workbook_name && (
              <p className="text-xs text-muted-foreground font-mono truncate mt-0.5">
                {run.id}
              </p>
            )}
          </div>
          <Badge variant={statusVariant(run.status)}>{run.status}</Badge>
        </div>
      </CardHeader>
      <CardContent>
        <p className="text-xs text-muted-foreground">
          {new Date(run.created_at).toLocaleString()}
        </p>
        {run.field_count !== undefined && (
          <p className="text-xs text-muted-foreground mt-1">
            {run.field_count} fields
          </p>
        )}
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const router = useRouter();
  const { runs, loading, error } = useMigrationList();

  function handleStarted(id: string) {
    router.push(`/migrate/${id}`);
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b px-6 py-4 flex items-center justify-between">
        <h1 className="text-xl font-semibold">Migration Tool</h1>
        <UploadDialog onStarted={handleStarted} />
      </header>
      <main className="max-w-4xl mx-auto px-6 py-8">
        <h2 className="text-lg font-medium mb-4">Migration Runs</h2>
        {loading && (
          <p className="text-muted-foreground text-sm">Loading…</p>
        )}
        {error && (
          <p className="text-destructive text-sm">{error}</p>
        )}
        {!loading && !error && runs.length === 0 && (
          <div className="text-center py-16 text-muted-foreground">
            <p className="text-sm">No migrations yet.</p>
            <p className="text-sm mt-1">
              Click <strong>New Migration</strong> to get started.
            </p>
          </div>
        )}
        <div className="grid gap-3 sm:grid-cols-2">
          {runs.map((run) => (
            <RunCard key={run.id} run={run} />
          ))}
        </div>
      </main>
    </div>
  );
}
