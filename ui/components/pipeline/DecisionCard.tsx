"use client";
import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { DecisionItem } from "@/hooks/useMigrationStream";
import { api } from "@/lib/api";

const LOOKML_TYPES = [
  "dimension",
  "measure",
  "dimension_group",
  "filter",
  "parameter",
  "unsupported",
];

interface DecisionCardProps {
  runId: string;
  decision: DecisionItem;
  onResolved: (field: string) => void;
}

export function DecisionCard({
  runId,
  decision,
  onResolved,
}: DecisionCardProps) {
  const [override, setOverride] = useState(decision.suggested);
  const [resolved, setResolved] = useState(false);
  const [loading, setLoading] = useState(false);

  async function submit(choice: string) {
    setLoading(true);
    try {
      await api.submitDecision(runId, {
        field: decision.field,
        decision: choice,
        reason: choice === decision.suggested ? "User accepted" : "User override",
      });
      setResolved(true);
      onResolved(decision.field);
    } finally {
      setLoading(false);
    }
  }

  if (resolved) {
    return (
      <Card className="border-green-200 bg-green-50">
        <CardContent className="pt-4 text-sm text-green-700">
          ✓ {decision.field} — confirmed as{" "}
          <strong>{override}</strong>
        </CardContent>
      </Card>
    );
  }

  const confidence = Math.round(decision.confidence * 100);
  const confColor =
    confidence >= 85
      ? "text-green-600"
      : confidence >= 60
        ? "text-amber-600"
        : "text-red-600";

  return (
    <Card>
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle className="text-sm font-mono">
            {decision.field}
          </CardTitle>
          <span className={`text-xs font-medium ${confColor}`}>
            {confidence}% confidence
          </span>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <div>
          <span className="text-xs text-muted-foreground">Suggested: </span>
          <Badge variant="secondary">{decision.suggested}</Badge>
        </div>
        {decision.reasoning && (
          <p className="text-xs text-muted-foreground">{decision.reasoning}</p>
        )}
        <div className="flex items-center gap-2">
          <Select value={override} onValueChange={(v) => v && setOverride(v)}>
            <SelectTrigger className="h-8 text-xs flex-1">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {LOOKML_TYPES.map((t) => (
                <SelectItem key={t} value={t}>
                  {t}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Button
            size="sm"
            variant="default"
            disabled={loading}
            onClick={() => submit(override)}
          >
            {override === decision.suggested ? "Accept" : "Override"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
