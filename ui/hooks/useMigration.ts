"use client";
import { useCallback, useEffect, useState } from "react";
import { api, RunSummary } from "@/lib/api";

export function useMigrationList() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listMigrations();
      setRuns(data);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { runs, loading, error, refresh };
}

export function useMigrationData(id: string) {
  const [graph, setGraph] = useState<unknown>(null);
  const [model, setModel] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([api.getGraph(id), api.getModel(id)])
      .then(([g, m]) => {
        setGraph(g);
        setModel(m);
      })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [id]);

  return { graph, model, loading, error };
}
