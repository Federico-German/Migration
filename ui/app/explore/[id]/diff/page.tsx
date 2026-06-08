"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { MigrationDiff } from "@/components/diff/MigrationDiff";
import { api } from "@/lib/api";

interface PageProps {
  params: Promise<{ id: string }>;
}

export default function DiffPage({ params }: PageProps) {
  const { id } = use(params);
  const [model, setModel] = useState<Record<string, unknown> | null>(null);
  const [lookml, setLookml] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getModel(id), api.getLookml(id)])
      .then(([m, l]) => {
        setModel(m as Record<string, unknown>);
        setLookml(l);
      })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [id]);

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b px-6 py-3 flex items-center gap-3">
        <Link
          href={`/explore/${id}`}
          className="text-sm text-muted-foreground hover:underline"
        >
          ← Explorer
        </Link>
        <span className="text-sm font-mono">{id} — Diff</span>
      </header>
      <main className="max-w-6xl mx-auto px-6 py-6">
        {loading && <p className="text-sm text-muted-foreground">Loading…</p>}
        {error && <p className="text-sm text-destructive">{error}</p>}
        {!loading && !error && model && (
          <MigrationDiff
            model={model as { views?: { name: string; fields: { name: string; datatype?: string; formula?: string; sql?: string }[] }[] }}
            lookml={lookml}
          />
        )}
      </main>
    </div>
  );
}
