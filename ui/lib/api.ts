/** Typed fetch wrappers for all REST endpoints. */

export interface RunSummary {
  id: string;
  status: "running" | "complete" | "paused" | "failed" | "unknown";
  created_at: string;
  field_count?: number;
  workbook_name?: string | null;
}

export interface FieldUpdate {
  lookml_type: string;
}

export interface DecisionPayload {
  field: string;
  decision: string;
  reason?: string;
}

export interface StartMigrationResponse {
  id: string;
  status: string;
}

const BASE = "";

async function apiFetch<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  listMigrations: (): Promise<RunSummary[]> =>
    apiFetch("/api/migrations"),

  startMigration: (
    file: File,
    config: { mode: string; target: string },
    datasourceFile?: File | null,
  ): Promise<StartMigrationResponse> => {
    const form = new FormData();
    form.append("file", file);
    form.append("config", JSON.stringify(config));
    if (datasourceFile) {
      form.append("datasource_file", datasourceFile);
    }
    return apiFetch("/api/migrations", { method: "POST", body: form });
  },

  getGraph: (id: string): Promise<unknown> =>
    apiFetch(`/api/migrations/${id}/graph`),

  getModel: (id: string): Promise<unknown> =>
    apiFetch(`/api/migrations/${id}/model`),

  getLookml: (id: string): Promise<Record<string, string>> =>
    apiFetch(`/api/migrations/${id}/lookml`),

  getReports: (id: string): Promise<Record<string, string>> =>
    apiFetch(`/api/migrations/${id}/reports`),

  getReasoning: (id: string): Promise<unknown[]> =>
    apiFetch(`/api/migrations/${id}/reasoning`),

  updateField: (
    id: string,
    fieldName: string,
    update: FieldUpdate
  ): Promise<unknown> =>
    apiFetch(`/api/migrations/${id}/fields/${fieldName}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(update),
    }),

  submitDecision: (
    id: string,
    payload: DecisionPayload
  ): Promise<unknown> =>
    apiFetch(`/api/migrations/${id}/decisions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
};
