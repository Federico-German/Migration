"use client";
import { useCallback, useState } from "react";
import { api, FieldContext, ReviewField } from "@/lib/api";

export type FieldReviewStatus = "pending" | "done";

export interface FieldReviewState {
  field: ReviewField;
  status: FieldReviewStatus;
}

export interface UseFieldReviewReturn {
  selectedField: string | null;
  fieldContext: FieldContext | null;
  loadingContext: boolean;
  contextError: string | null;
  accepting: boolean;
  selectField: (fieldName: string) => void;
  acceptField: (lookml: string) => Promise<void>;
  fieldStatuses: Record<string, FieldReviewStatus>;
}

export function useFieldReview(runId: string): UseFieldReviewReturn {
  const [selectedField, setSelectedField] = useState<string | null>(null);
  const [fieldContext, setFieldContext] = useState<FieldContext | null>(null);
  const [loadingContext, setLoadingContext] = useState(false);
  const [contextError, setContextError] = useState<string | null>(null);
  const [accepting, setAccepting] = useState(false);
  const [fieldStatuses, setFieldStatuses] = useState<
    Record<string, FieldReviewStatus>
  >({});

  const selectField = useCallback(
    (fieldName: string) => {
      setSelectedField(fieldName);
      setFieldContext(null);
      setContextError(null);
      setLoadingContext(true);
      api
        .getFieldContext(runId, fieldName)
        .then((ctx) => {
          setFieldContext(ctx);
        })
        .catch((err: unknown) => {
          setContextError(err instanceof Error ? err.message : String(err));
        })
        .finally(() => {
          setLoadingContext(false);
        });
    },
    [runId]
  );

  const acceptField = useCallback(
    async (lookml: string) => {
      if (!selectedField) return;
      setAccepting(true);
      try {
        await api.acceptField(runId, selectedField, lookml);
        setFieldStatuses((prev) => ({ ...prev, [selectedField]: "done" }));
      } finally {
        setAccepting(false);
      }
    },
    [runId, selectedField]
  );

  return {
    selectedField,
    fieldContext,
    loadingContext,
    contextError,
    accepting,
    selectField,
    acceptField,
    fieldStatuses,
  };
}
