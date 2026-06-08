"""Deterministic field classification rule engine."""
from __future__ import annotations

import re
from typing import Optional

from tableau_migrate.semantic.models import NormalizedField
from tableau_migrate.classification.result import ClassificationResult

# Sentinel — patched in tests to detect accidental LLM calls from this module
_llm_provider = None

# ---------------------------------------------------------------------------
# Unsupported formula pattern detection
# ---------------------------------------------------------------------------

_TABLE_CALC_PATTERN = re.compile(
    r"\b(RUNNING_TOTAL|WINDOW_SUM|WINDOW_AVG|WINDOW_MIN|WINDOW_MAX"
    r"|RANK|RANK_UNIQUE|RANK_DENSE|RANK_MODIFIED|RANK_PERCENTILE"
    r"|INDEX|SIZE|FIRST|LAST|LOOKUP|PREVIOUS_VALUE"
    r"|SCRIPT_STR|SCRIPT_INT|SCRIPT_REAL|SCRIPT_BOOL)\s*\(",
    re.IGNORECASE,
)

_LOD_PATTERN = re.compile(r"\{\s*(FIXED|INCLUDE|EXCLUDE)\b", re.IGNORECASE)

_AMBIGUOUS_PATTERN = re.compile(
    r"\bATTR\s*\(|RAWSQLAGG\s*\(|RAWSQL\s*\(|TOTAL\s*\(",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Supported formula patterns (deterministically translatable)
# ---------------------------------------------------------------------------

_SUPPORTED_FORMULA_KEYWORDS = re.compile(
    r"^[\s\[\]a-zA-Z0-9_+\-*/().,\"'<>=!&|%~\^]+$"
)


def _is_table_calc(formula: str) -> bool:
    return bool(_TABLE_CALC_PATTERN.search(formula))


def _is_lod(formula: str) -> bool:
    return bool(_LOD_PATTERN.search(formula))


def _is_nested_lod(formula: str) -> bool:
    """Return True if the formula contains two or more LOD expressions."""
    return len(_LOD_PATTERN.findall(formula)) >= 2


def _is_ambiguous(formula: str) -> bool:
    return bool(_AMBIGUOUS_PATTERN.search(formula))


# ---------------------------------------------------------------------------
# Main classification entry point
# ---------------------------------------------------------------------------

def classify_field(
    field: NormalizedField,
    llm_enabled: bool = False,
) -> ClassificationResult:
    """Classify a normalized field into a migration category.

    Applies deterministic rules first. Falls back to LLM escalation only when
    ``llm_enabled=True`` and no deterministic rule fires. Without LLM, ambiguous
    fields become ``needs_human_review``.

    Args:
        field: The NormalizedField to classify.
        llm_enabled: Whether to invoke the LLM provider for ambiguous cases.

    Returns:
        A ClassificationResult with category, confidence, and reason.
    """
    formula = field.formula

    # --- Calculated field path ---
    if formula is not None:
        # Unsupported: table calculations
        if _is_table_calc(formula):
            return ClassificationResult(
                category="unsupported",
                confidence=1.0,
                reason=(
                    "Formula contains a table calculation function "
                    f"(e.g. RUNNING_TOTAL, WINDOW_SUM): {formula!r}"
                ),
                human_review_recommended=True,
            )
        # LOD expressions: nested stay unsupported; simple → lod_expression
        if _is_lod(formula):
            if _is_nested_lod(formula):
                return ClassificationResult(
                    category="unsupported",
                    confidence=1.0,
                    reason=(
                        f"Formula contains a nested LOD expression: "
                        f"{formula!r}"
                    ),
                    human_review_recommended=True,
                )
            return ClassificationResult(
                category="lod_expression",
                confidence=0.0,
                reason=(
                    f"Formula contains a LOD expression (FIXED/INCLUDE/EXCLUDE): "
                    f"{formula!r}"
                ),
                human_review_recommended=True,
            )
        # Ambiguous: cannot be deterministically classified
        if _is_ambiguous(formula):
            return _handle_ambiguous(field, formula, llm_enabled)

        # Supported calculated field: use role to determine measure vs dimension
        if field.role == "measure":
            return ClassificationResult(
                category="calculated_measure",
                confidence=0.85,
                reason="Calculated field with measure role and supported formula.",
            )
        return ClassificationResult(
            category="calculated_dimension",
            confidence=0.85,
            reason="Calculated field with dimension role and supported formula.",
        )

    # --- Plain field path (deterministic) ---
    datatype = (field.datatype or "").lower()
    role = (field.role or "").lower()

    if datatype in ("date", "datetime"):
        return ClassificationResult(
            category="date_dimension_group",
            confidence=1.0,
            reason=f"Field has datatype={datatype!r}; maps to LookML dimension_group.",
        )

    if role == "measure":
        return ClassificationResult(
            category="measure",
            confidence=1.0,
            reason=f"Field has role='measure' and datatype={datatype!r}.",
        )

    if role == "dimension":
        return ClassificationResult(
            category="dimension",
            confidence=1.0,
            reason=f"Field has role='dimension' and datatype={datatype!r}.",
        )

    # Fallback for unknown role/datatype
    return _handle_ambiguous(field, formula, llm_enabled)


def _handle_ambiguous(
    field: NormalizedField,
    formula: Optional[str],
    llm_enabled: bool,
) -> ClassificationResult:
    """Handle a field that could not be classified deterministically."""
    if not llm_enabled or _llm_provider is None:
        return ClassificationResult(
            category="needs_human_review",
            confidence=0.0,
            reason=(
                "Could not classify deterministically and LLM is disabled. "
                "Manual review required."
            ),
            human_review_recommended=True,
        )

    # LLM path
    field_info = {
        "name": field.name,
        "label": field.label,
        "datatype": field.datatype,
        "role": field.role,
        "formula": formula,
    }
    llm_result = _llm_provider.classify_field(field_info)
    return ClassificationResult(
        category=llm_result.get("category", "needs_human_review"),
        confidence=float(llm_result.get("confidence", 0.5)),
        reason=llm_result.get("reason", "LLM-assisted classification."),
        provider="openai",
        model=getattr(_llm_provider, "model", None),
        human_review_recommended=llm_result.get("category") in (
            "needs_human_review", None
        ),
    )
