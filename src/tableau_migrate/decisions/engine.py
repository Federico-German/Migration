"""Migration decision engine: auto and assisted modes."""
from __future__ import annotations

import uuid
from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

class DecisionOption(BaseModel):
    """A discrete option presented in a DecisionRequest."""

    id: str
    label: str
    recommended: bool = False

    model_config = {"frozen": True}


class DecisionRequest(BaseModel):
    """Emitted when assisted mode pauses for human input."""

    decision_id: str
    object_id: str
    object_name: str
    object_type: str
    reason: str
    confidence: float
    options: List[DecisionOption] = Field(default_factory=list)

    model_config = {"frozen": True}


class DecisionResponse(BaseModel):
    """Human response to a DecisionRequest."""

    decision_id: str
    chosen_option_id: str

    model_config = {"frozen": True}


class MigrationDecisionLogEntry(BaseModel):
    """A single entry in the migration decision log."""

    object_id: str
    object_type: str
    original_name: str
    decision: str
    confidence: float
    reason: str
    source: str  # 'auto' or 'human'
    assumptions: str = ""
    human_review_recommended: bool = False
    provider: Optional[str] = None
    model: Optional[str] = None
    input_summary: Optional[str] = None
    output_summary: Optional[str] = None

    model_config = {"frozen": True}


class UnsupportedFeatureEntry(BaseModel):
    """An entry in the unsupported-features report."""

    feature_type: str
    source_object_id: str
    reason: str
    recommended_next_action: str

    model_config = {"frozen": True}


class DecisionItem(BaseModel):
    """Input to the decision engine for a single migration object."""

    object_id: str
    object_name: str
    object_type: str
    category: str
    confidence: float
    reason: str
    is_unsupported: bool = False

    model_config = {"frozen": True}


class DecisionResult(BaseModel):
    """Result returned by DecisionEngine.process()."""

    paused: bool = False
    decision_request: Optional[DecisionRequest] = None
    decision_log_entry: Optional[MigrationDecisionLogEntry] = None
    unsupported_feature_entry: Optional[UnsupportedFeatureEntry] = None
    warning: Optional[str] = None

    model_config = {"frozen": True}


# ---------------------------------------------------------------------------
# Decision engine
# ---------------------------------------------------------------------------

class DecisionEngine:
    """Processes migration decisions in auto or assisted mode."""

    def __init__(
        self,
        mode: str = "auto",
        confidence_threshold: float = 0.8,
    ) -> None:
        if mode not in {"auto", "assisted"}:
            raise ValueError(f"Unknown mode: {mode!r}. Expected 'auto' or 'assisted'.")
        self.mode = mode
        self.confidence_threshold = confidence_threshold
        self._log: List[MigrationDecisionLogEntry] = []
        # Pending requests awaiting a response (keyed by decision_id)
        self._pending: dict[str, DecisionItem] = {}

    def process(self, item: DecisionItem) -> DecisionResult:
        """Process a migration decision item.

        In auto mode: always produces a log entry, never pauses.
        In assisted mode: pauses (returns DecisionRequest) when confidence is
        below threshold or item is unsupported.

        Args:
            item: The migration object to decide on.

        Returns:
            A DecisionResult with log entry, optional decision request, and warnings.
        """
        unsupported_entry: Optional[UnsupportedFeatureEntry] = None
        warning: Optional[str] = None

        # Record unsupported feature entry regardless of mode
        if item.is_unsupported or item.category in {"unsupported", "needs_human_review"}:
            unsupported_entry = UnsupportedFeatureEntry(
                feature_type=item.category,
                source_object_id=item.object_id,
                reason=item.reason,
                recommended_next_action=(
                    "Review manually and decide whether to exclude, "
                    "document as out-of-scope, or refactor before migration."
                ),
            )

        needs_human = (
            item.confidence < self.confidence_threshold
            or item.category in {"unsupported", "needs_human_review"}
        )

        # Assisted mode: pause for low-confidence / unsupported items
        if self.mode == "assisted" and needs_human:
            decision_id = str(uuid.uuid4())
            req = DecisionRequest(
                decision_id=decision_id,
                object_id=item.object_id,
                object_name=item.object_name,
                object_type=item.object_type,
                reason=item.reason,
                confidence=item.confidence,
                options=[
                    DecisionOption(
                        id="exclude",
                        label="Exclude from migration (document as unsupported)",
                        recommended=True,
                    ),
                    DecisionOption(
                        id="include_as_review",
                        label="Include with needs_human_review flag",
                        recommended=False,
                    ),
                ],
            )
            self._pending[decision_id] = item
            return DecisionResult(
                paused=True,
                decision_request=req,
                unsupported_feature_entry=unsupported_entry,
            )

        # Auto mode (or assisted high-confidence): record and proceed
        if needs_human:
            warning = (
                f"Low-confidence decision for {item.object_id!r} "
                f"(confidence={item.confidence:.2f}); applying default behavior."
            )

        log_entry = MigrationDecisionLogEntry(
            object_id=item.object_id,
            object_type=item.object_type,
            original_name=item.object_name,
            decision=item.category,
            confidence=item.confidence,
            reason=item.reason,
            source="auto",
            human_review_recommended=needs_human,
        )
        self._log.append(log_entry)

        return DecisionResult(
            paused=False,
            decision_log_entry=log_entry,
            unsupported_feature_entry=unsupported_entry,
            warning=warning,
        )

    def apply_response(self, response: DecisionResponse) -> DecisionResult:
        """Apply a human DecisionResponse and record it in the log.

        Args:
            response: The human's choice for a previously emitted request.

        Returns:
            A DecisionResult with the human decision logged.
        """
        item = self._pending.pop(response.decision_id, None)
        if item is None:
            raise ValueError(
                f"No pending decision with id {response.decision_id!r}."
            )

        log_entry = MigrationDecisionLogEntry(
            object_id=item.object_id,
            object_type=item.object_type,
            original_name=item.object_name,
            decision=response.chosen_option_id,
            confidence=item.confidence,
            reason=item.reason,
            source="human",
            human_review_recommended=False,
        )
        self._log.append(log_entry)

        return DecisionResult(
            paused=False,
            decision_log_entry=log_entry,
        )

    def get_decision_log(self) -> List[MigrationDecisionLogEntry]:
        """Return all recorded decision log entries."""
        return list(self._log)
