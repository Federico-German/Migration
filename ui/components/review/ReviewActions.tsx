"use client";
import { Check, ChevronRight, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";

interface ReviewActionsProps {
  onAccept: () => void;
  onSkip: () => void;
  onApplyOverrides: () => void;
  accepting: boolean;
  applying: boolean;
  hasNextField: boolean;
}

export function ReviewActions({
  onAccept,
  onSkip,
  onApplyOverrides,
  accepting,
  applying,
  hasNextField,
}: ReviewActionsProps) {
  return (
    <div className="flex items-center justify-between pt-3 border-t">
      <div className="flex gap-2">
        <Button
          size="sm"
          onClick={onAccept}
          disabled={accepting}
        >
          {accepting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" />
          ) : (
            <Check className="h-3.5 w-3.5 mr-1" />
          )}
          Accept
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={onSkip}
          disabled={accepting}
        >
          {hasNextField ? (
            <>
              Skip <ChevronRight className="h-3.5 w-3.5 ml-1" />
            </>
          ) : (
            "Skip"
          )}
        </Button>
      </div>
      <Button
        size="sm"
        variant="secondary"
        onClick={onApplyOverrides}
        disabled={applying}
      >
        {applying && <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" />}
        Apply Overrides
      </Button>
    </div>
  );
}
