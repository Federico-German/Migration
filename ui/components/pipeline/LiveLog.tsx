"use client";
import { useEffect, useRef, useState } from "react";

interface LogEntry {
  ts: string;
  message: string;
}

interface LiveLogProps {
  entries: LogEntry[];
}

export function LiveLog({ entries }: LiveLogProps) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const [autoScroll, setAutoScroll] = useState(true);

  useEffect(() => {
    if (autoScroll) {
      bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [entries, autoScroll]);

  function handleScroll() {
    const el = containerRef.current;
    if (!el) return;
    const atBottom =
      el.scrollHeight - el.scrollTop - el.clientHeight < 32;
    setAutoScroll(atBottom);
  }

  return (
    <div
      ref={containerRef}
      onScroll={handleScroll}
      className="h-56 overflow-y-auto rounded border bg-muted/30 p-3 font-mono text-xs space-y-0.5"
    >
      {entries.length === 0 && (
        <span className="text-muted-foreground">Waiting for logs…</span>
      )}
      {entries.map((e, i) => (
        <div key={i} className="flex gap-2">
          <span className="shrink-0 text-muted-foreground">
            {new Date(e.ts).toLocaleTimeString()}
          </span>
          <span>{e.message}</span>
        </div>
      ))}
      <div ref={bottomRef} />
    </div>
  );
}
