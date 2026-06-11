"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, Loader2 } from "lucide-react";
import { ReviewSidebar } from "@/components/review/ReviewSidebar";
import { FieldContext as FieldContextPanel } from "@/components/review/FieldContext";
import { LookMLEditor } from "@/components/review/LookMLEditor";
import { ReviewActions } from "@/components/review/ReviewActions";
import { useFieldReview } from "@/hooks/useFieldReview";
import { useRouter } from "next/navigation";
import { api, ReviewField, FieldContext } from "@/lib/api";

interface PageProps {
  params: Promise<{ id: string }>;
}

function _buildFallbackLookml(ctx: FieldContext): string {
  const type = ctx.lookml_type ?? "dimension";
  const sql = ctx.sql ? `\n  sql: ${ctx.sql} ;;` : "";
  return `${type}: ${ctx.name} {\n  type: ${type}${sql}\n}`;
}

export default function ReviewPage({ params }: PageProps) {
  const { id } = use(params);
  const [reviewFields, setReviewFields] = useState<ReviewField[]>([]);
  const [loadingSummary, setLoadingSummary] = useState(true);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [editorValue, setEditorValue] = useState("");
  const [applying, setApplying] = useState(false);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [applySuccess, setApplySuccess] = useState(false);
  const [pendingCount, setPendingCount] = useState(0);
  const router = useRouter();

  const {
    selectedField,
    fieldContext,
    loadingContext,
    contextError,
    accepting,
    selectField,
    acceptField,
    fieldStatuses,
  } = useFieldReview(id);

  useEffect(() => {
    api
      .getReviewSummary(id)
      .then((summary) => {
        const sorted = [...summary.review_fields].sort(
          (a, b) => (a.confidence ?? 1) - (b.confidence ?? 1)
        );
        setReviewFields(sorted);
        if (sorted.length > 0) {
          selectField(sorted[0].field);
        }
      })
      .catch((err: unknown) => {
        setSummaryError(err instanceof Error ? err.message : String(err));
      })
      .finally(() => setLoadingSummary(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => {
    if (!fieldContext) return;
    if (fieldContext.current_lookml) {
      setEditorValue(fieldContext.current_lookml);
    } else {
      setEditorValue(_buildFallbackLookml(fieldContext));
    }
  }, [fieldContext]);

  const currentIndex = reviewFields.findIndex((f) => f.field === selectedField);
  const hasNextField = currentIndex < reviewFields.length - 1;

  function handleSkip() {
    if (hasNextField) {
      selectField(reviewFields[currentIndex + 1].field);
    }
  }

  async function handleAccept() {
    await acceptField(editorValue);
    setPendingCount((n) => n + 1);
    setApplySuccess(false);
    if (hasNextField) {
      selectField(reviewFields[currentIndex + 1].field);
    }
  }

  async function handleApplyOverrides() {
    setApplying(true);
    setApplyError(null);
    setApplySuccess(false);
    try {
      await api.applyOverrides(id);
      setPendingCount(0);
      setApplySuccess(true);
    } catch (err: unknown) {
      setApplyError(err instanceof Error ? err.message : String(err));
    } finally {
      setApplying(false);
    }
  }

  function handleBackToResults() {
    if (pendingCount > 0) {
      const ok = window.confirm(
        `You have ${pendingCount} accepted override${pendingCount !== 1 ? "s" : ""} that haven't been applied to the .lkml files yet.\n\nClick "Apply Overrides" first, or click OK to leave anyway (overrides are saved and can be applied later).`
      );
      if (!ok) return;
    }
    router.push(`/explore/${id}`);
  }

  return (
    <div className="h-screen bg-background flex flex-col overflow-hidden">
      <header className="border-b px-6 py-4 flex items-center justify-between shrink-0">
        <div>
          <button
            onClick={handleBackToResults}
            className="text-sm text-muted-foreground hover:underline"
          >
            ← Back to Results
          </button>
          <h1 className="text-lg font-semibold mt-1">Review Fields</h1>
          <p className="text-xs text-muted-foreground font-mono">{id}</p>
        </div>
        {pendingCount > 0 && !applySuccess && (
          <div className="flex items-center gap-2 rounded border border-amber-300 bg-amber-50 px-4 py-2 text-xs text-amber-700">
            <AlertCircle className="h-3.5 w-3.5 shrink-0" />
            <span><strong>{pendingCount}</strong> accepted — click <strong>Apply Overrides</strong> to save to .lkml</span>
          </div>
        )}
      </header>

      {loadingSummary ? (
        <div className="flex-1 flex items-center justify-center gap-2 text-muted-foreground">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading review fields…
        </div>
      ) : summaryError ? (
        <div className="flex-1 flex items-center justify-center">
          <div className="flex items-center gap-2 text-destructive text-sm">
            <AlertCircle className="h-4 w-4" />
            {summaryError}
          </div>
        </div>
      ) : reviewFields.length === 0 ? (
        <div className="flex-1 flex items-center justify-center text-muted-foreground text-sm">
          No fields need review.{" "}
          <Link href={`/explore/${id}`} className="ml-1 underline">
            View results →
          </Link>
        </div>
      ) : (
        <div className="flex flex-1 overflow-hidden">
          <ReviewSidebar
            fields={reviewFields}
            selectedField={selectedField}
            fieldStatuses={fieldStatuses}
            onSelect={(f) => {
              selectField(f);
            }}
          />

          <main className="flex-1 flex flex-col min-h-0 overflow-hidden">
            {/* scrollable content */}
            <div className="flex-1 overflow-y-auto px-6 py-4 flex flex-col gap-4">
              {applyError && (
                <div className="flex items-center gap-2 rounded border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  {applyError}
                </div>
              )}
              {applySuccess && (
                <div className="flex items-center justify-between rounded border border-green-300 bg-green-50 px-4 py-3 text-sm text-green-700">
                  <span>Overrides applied to .lkml files.</span>
                  <Link href={`/explore/${id}`} className="font-medium underline">
                    View Results →
                  </Link>
                </div>
              )}
              {!selectedField && (
                <p className="text-sm text-muted-foreground">
                  Select a field from the sidebar to begin reviewing.
                </p>
              )}

              {selectedField && (
                <>
                  <div>
                    <h2 className="text-base font-semibold mb-1">
                      {selectedField.split(".").pop()}
                    </h2>
                    <p className="text-xs text-muted-foreground font-mono">
                      {selectedField}
                    </p>
                  </div>

                  {loadingContext ? (
                    <div className="flex items-center gap-2 text-muted-foreground text-sm">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Loading field context…
                    </div>
                  ) : contextError ? (
                    <div className="flex items-center gap-2 text-destructive text-sm">
                      <AlertCircle className="h-4 w-4" />
                      {contextError}
                    </div>
                  ) : fieldContext ? (
                    <>
                      <details open className="rounded border bg-card">
                        <summary className="px-4 py-2 text-xs font-semibold text-muted-foreground uppercase tracking-wide cursor-pointer select-none">
                          Field Context
                        </summary>
                        <div className="px-4 pb-4">
                          <FieldContextPanel context={fieldContext} />
                        </div>
                      </details>

                      <div className="flex flex-col flex-1 min-h-0">
                        <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">
                          LookML Editor — edit then click Accept
                        </h3>
                        <LookMLEditor
                          value={editorValue}
                          onChange={setEditorValue}
                          minHeight="180px"
                        />
                      </div>
                    </>
                  ) : null}
                </>
              )}
            </div>

            {/* sticky actions bar — always visible */}
            {fieldContext && (
              <div className="shrink-0 border-t bg-background px-6 py-3">
                <ReviewActions
                  onAccept={handleAccept}
                  onSkip={handleSkip}
                  onApplyOverrides={handleApplyOverrides}
                  accepting={accepting}
                  applying={applying}
                  hasNextField={hasNextField}
                />
              </div>
            )}
          </main>
        </div>
      )}
    </div>
  );
}
