"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SemanticGraph } from "@/components/graph/SemanticGraph";
import { FieldTable, FieldRow } from "@/components/fields/FieldTable";
import { CodePreview } from "@/components/lookml/CodePreview";
import { ReportsViewer } from "@/components/explorer/ReportsViewer";
import {
  ReasoningInspector,
  ReasoningRecord,
} from "@/components/explorer/ReasoningInspector";
import { MigrationDiff } from "@/components/diff/MigrationDiff";
import { api } from "@/lib/api";
import { Expand, ClipboardEdit } from "lucide-react";

interface PageProps {
  params: Promise<{ id: string }>;
}

interface ModelView {
  name: string;
  fields?: FieldRow[];
}

interface Model {
  views?: ModelView[];
}

export default function ExplorerPage({ params }: PageProps) {
  const { id } = use(params);
  const [model, setModel] = useState<Model | null>(null);
  const [lookml, setLookml] = useState<Record<string, string>>({});
  const [reports, setReports] = useState<Record<string, string>>({});
  const [reasoning, setReasoning] = useState<ReasoningRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [workbookName, setWorkbookName] = useState<string | null>(null);
  const [reviewCount, setReviewCount] = useState<number>(0);
  const [overriddenFields, setOverriddenFields] = useState<Set<string>>(new Set());

  useEffect(() => {
    api.getReviewSummary(id).then((s) => setReviewCount(s.needs_review)).catch(() => { });
    api.getOverrides(id).then((entries) => {
      setOverriddenFields(new Set(entries.map((e) => e.field)));
    }).catch(() => { });
  }, [id]);

  useEffect(() => {
    api.listMigrations().then((runs) => {
      const run = runs.find((r) => r.id === id);
      if (run?.workbook_name) setWorkbookName(run.workbook_name);
    }).catch(() => { });
  }, [id]);

  useEffect(() => {
    Promise.all([
      api.getModel(id),
      api.getLookml(id).catch(() => ({})),
      api.getReports(id).catch(() => ({})),
      api.getReasoning(id).catch(() => []),
    ])
      .then(([m, l, r, rlog]) => {
        setModel(m as Model);
        setLookml(l as Record<string, string>);
        setReports(r as Record<string, string>);
        setReasoning(rlog as ReasoningRecord[]);
      })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [id]);

  const allFields: FieldRow[] = (model?.views ?? []).flatMap(
    (v) => v.fields ?? []
  );

  function handleFieldUpdated(name: string, newType: string) {
    setModel((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        views: prev.views?.map((v) => ({
          ...v,
          fields: v.fields?.map((f) =>
            f.name === name ? { ...f, lookml_type: newType } : f
          ),
        })),
      };
    });
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b px-6 py-3 flex items-center justify-between">
        <div>
          <Link
            href="/"
            className="text-sm text-muted-foreground hover:underline"
          >
            ← Dashboard
          </Link>
          <h1 className="text-base font-semibold mt-0.5 truncate">
            {workbookName ?? id}
          </h1>
          {workbookName && (
            <p className="text-xs text-muted-foreground font-mono truncate">{id}</p>
          )}
        </div>
        {reviewCount > 0 && (
          <Link
            href={`/migrate/${id}/review`}
            className="flex items-center gap-1.5 rounded border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-700 hover:bg-amber-100 transition-colors"
          >
            <ClipboardEdit className="h-3.5 w-3.5" />
            Review {reviewCount} field{reviewCount !== 1 ? "s" : ""}
          </Link>
        )}
      </header>

      <main className="max-w-6xl mx-auto px-6 py-6">
        {loading && (
          <p className="text-sm text-muted-foreground">Loading…</p>
        )}
        {error && (
          <p className="text-sm text-destructive">{error}</p>
        )}
        {!loading && !error && (
          <Tabs defaultValue="fields">
            <TabsList className="mb-4">
              <TabsTrigger value="fields">
                Fields {allFields.length > 0 && `(${allFields.length})`}
              </TabsTrigger>
              <TabsTrigger value="graph">Graph</TabsTrigger>
              <TabsTrigger value="lookml">LookML</TabsTrigger>
              <TabsTrigger value="reports">Debugging</TabsTrigger>
              <TabsTrigger value="diff">Mapping</TabsTrigger>
              <TabsTrigger value="reasoning">Reasoning</TabsTrigger>
            </TabsList>

            <TabsContent value="graph">
              <div className="relative h-[560px] rounded border overflow-hidden">
                <SemanticGraph runId={id} />
                <Link
                  href={`/explore/${id}/graph`}
                  className="absolute top-2 right-2 z-20 flex items-center gap-1 rounded bg-background/80 px-2 py-1 text-xs border shadow hover:bg-background"
                >
                  <Expand className="h-3 w-3" />
                  Expand
                </Link>
              </div>
            </TabsContent>

            <TabsContent value="fields">
              <FieldTable
                fields={allFields}
                runId={id}
                onFieldUpdated={handleFieldUpdated}
                overriddenFields={overriddenFields}
              />
            </TabsContent>

            <TabsContent value="lookml">
              <CodePreview files={lookml} />
            </TabsContent>

            <TabsContent value="reports">
              <ReportsViewer reports={reports} />
            </TabsContent>

            <TabsContent value="reasoning">
              <ReasoningInspector records={reasoning} />
            </TabsContent>

            <TabsContent value="diff">
              <MigrationDiff
                model={
                  model as {
                    views?: {
                      name: string;
                      fields: {
                        name: string;
                        datatype?: string;
                        formula?: string;
                        sql?: string;
                      }[];
                    }[];
                  }
                }
                lookml={lookml}
              />
            </TabsContent>
          </Tabs>
        )}
      </main>
    </div>
  );
}
