"use client";
import { useCallback, useEffect, useRef, useState } from "react";

export interface ReviewSummary {
  total_fields: number;
  auto_translated: number;
  needs_review: number;
  review_fields: { field: string; confidence: number | null; lookml_type: string | null; formula: string }[];
}

export interface PhaseEvent {
  phase: string;
  status: string;
  final?: boolean;
  decisions?: DecisionItem[];
  message?: string;
  type?: string;
  review_summary?: ReviewSummary;
}

export interface DecisionItem {
  field: string;
  suggested: string;
  confidence: number;
  reasoning: string;
}

export interface PhaseStatus {
  [phase: string]: "pending" | "running" | "complete";
}

export interface StreamState {
  phases: PhaseStatus;
  logs: { ts: string; message: string }[];
  pendingDecisions: DecisionItem[];
  connected: boolean;
  done: boolean;
  error: string | null;
  reviewSummary: ReviewSummary | null;
}

const PHASES = ["ingest", "analyze", "decide", "generate", "validate"];

const BACKOFF_BASE = 1000;
const BACKOFF_MAX = 30000;

export function useMigrationStream(runId: string): StreamState {
  const [phases, setPhases] = useState<PhaseStatus>(() =>
    Object.fromEntries(PHASES.map((p) => [p, "pending"]))
  );
  const [logs, setLogs] = useState<{ ts: string; message: string }[]>([]);
  const [pendingDecisions, setPendingDecisions] = useState<DecisionItem[]>(
    []
  );
  const [connected, setConnected] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reviewSummary, setReviewSummary] = useState<ReviewSummary | null>(null);

  const retriesRef = useRef(0);
  const wsRef = useRef<WebSocket | null>(null);
  const doneRef = useRef(false);

  const connect = useCallback(() => {
    if (doneRef.current) return;

    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const apiHost = process.env.NEXT_PUBLIC_API_HOST
      ? `${window.location.hostname}:${process.env.NEXT_PUBLIC_API_HOST.split(":").pop()}`
      : window.location.host;
    const ws = new WebSocket(
      `${protocol}://${apiHost}/ws/migrate/${runId}`
    );
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      setError(null);
      retriesRef.current = 0;
    };

    ws.onmessage = (e) => {
      let event: PhaseEvent;
      try {
        event = JSON.parse(e.data as string);
      } catch {
        return;
      }

      if (event.type === "log" && event.message) {
        setLogs((prev) => [
          ...prev,
          { ts: new Date().toISOString(), message: event.message! },
        ]);
        return;
      }

      if (event.type === "error") {
        setError(event.message ?? "Unknown error");
        doneRef.current = true;
        setDone(true);
        ws.close();
        return;
      }

      if (event.phase) {
        setPhases((prev) => ({ ...prev, [event.phase]: event.status as "running" | "complete" }));

        if (event.status === "waiting_human" && event.decisions) {
          setPendingDecisions(event.decisions);
        }

        if (event.final) {
          if (event.review_summary) {
            setReviewSummary(event.review_summary);
          }
          doneRef.current = true;
          setDone(true);
          ws.close();
        }
      }
    };

    ws.onerror = () => {
      if (!doneRef.current) {
        setError("WebSocket connection failed");
      }
    };

    ws.onclose = () => {
      setConnected(false);
      if (!doneRef.current) {
        const delay = Math.min(
          BACKOFF_BASE * 2 ** retriesRef.current,
          BACKOFF_MAX
        );
        retriesRef.current += 1;
        setTimeout(connect, delay);
      }
    };
  }, [runId]);

  useEffect(() => {
    doneRef.current = false;
    connect();
    return () => {
      wsRef.current?.close();
    };
  }, [connect]);

  return { phases, logs, pendingDecisions, connected, done, error, reviewSummary };
}
