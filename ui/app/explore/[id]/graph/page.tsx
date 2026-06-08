"use client";
import { use } from "react";
import Link from "next/link";
import { SemanticGraph } from "@/components/graph/SemanticGraph";

interface PageProps {
  params: Promise<{ id: string }>;
}

export default function GraphPage({ params }: PageProps) {
  const { id } = use(params);
  return (
    <div className="h-screen flex flex-col">
      <header className="border-b px-4 py-2 flex items-center justify-between shrink-0">
        <Link
          href={`/explore/${id}`}
          className="text-sm text-muted-foreground hover:underline"
        >
          ← Explorer
        </Link>
        <span className="text-sm font-mono">{id} — Graph</span>
      </header>
      <div className="flex-1 min-h-0">
        <SemanticGraph runId={id} />
      </div>
    </div>
  );
}
