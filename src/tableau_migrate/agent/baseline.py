"""Deterministic baseline builder.

Bridges the gap between inventory models and EnrichedSemanticModel
by using existing deterministic pipelines (normalize, classify, translate)
without any LLM calls.
"""
from __future__ import annotations

from typing import Any, Optional

from tableau_migrate.calculations.translator import translate_formula
from tableau_migrate.lookml.agg_utils import _has_aggregate_function
from tableau_migrate.classification.rules import classify_field
from tableau_migrate.inventory.models import DatasourceInventory
from tableau_migrate.semantic.models import NormalizedDatasource
from tableau_migrate.semantic.normalize import normalize_identifier


# ---------------------------------------------------------------------------
# Measure-type inference (mirrors lookml/renderer.py _MEASURE_TYPE_MAP)
# ---------------------------------------------------------------------------

_MEASURE_TYPE_MAP: dict[str, str] = {
    "integer": "sum",
    "real": "sum",
    "string": "count_distinct",
}


def _infer_measure_type(datatype: Optional[str]) -> str:
    """Return the LookML measure type for a given Tableau datatype.

    Falls back to ``"sum"`` for unknown or ``None`` datatypes.
    """
    if datatype is None:
        return "sum"
    return _MEASURE_TYPE_MAP.get(datatype.lower(), "sum")


# ---------------------------------------------------------------------------
# Category-to-LookML mapping table (Decision 2 in design.md)
# ---------------------------------------------------------------------------

CATEGORY_TO_LOOKML_MAP: dict[str, dict[str, Any]] = {
    "dimension": {
        "lookml_type": "dimension",
        "needs_human_review": False,
    },
    "measure": {
        "lookml_type": "measure",
        "needs_human_review": False,
    },
    "date_dimension_group": {
        "lookml_type": "dimension_group",
        "needs_human_review": False,
    },
    "calculated_dimension": {
        "lookml_type": "dimension",
        "needs_human_review": False,
    },
    "calculated_measure": {
        "lookml_type": "measure",
        "needs_human_review": False,
    },
    "unsupported": {
        "lookml_type": "unsupported",
        "needs_human_review": True,
    },
    "needs_human_review": {
        "lookml_type": "dimension",
        "needs_human_review": True,
    },
}

_UNKNOWN_CATEGORY_DEFAULT: dict[str, Any] = {
    "lookml_type": "dimension",
    "needs_human_review": True,
}


def map_category_to_lookml(
    category: str,
    datatype: Optional[str] = None,
) -> dict[str, Any]:
    """Map a classification category to LookML field attributes.

    Returns a dict with at least ``lookml_type`` and
    ``needs_human_review`` keys.  For measure types, also includes
    ``measure_type``.

    Unknown categories default to ``dimension`` with
    ``needs_human_review=True``.
    """
    entry = CATEGORY_TO_LOOKML_MAP.get(
        category, _UNKNOWN_CATEGORY_DEFAULT,
    )
    result = dict(entry)
    if result["lookml_type"] == "measure":
        result["measure_type"] = _infer_measure_type(datatype)
    return result


# ---------------------------------------------------------------------------
# Rehydrate inventory models from raw dict (Decision 3)
# ---------------------------------------------------------------------------


def _rehydrate_datasource(
    ds_dict: dict[str, Any],
) -> DatasourceInventory:
    """Reconstruct a ``DatasourceInventory`` from a raw dict.

    The dict originates from ``WorkbookInventory.model_dump()`` after
    ``_redact_sensitive()`` has replaced connection details with
    ``"[REDACTED]"``.  Pydantic's ``model_validate`` handles this
    cleanly.
    """
    return DatasourceInventory.model_validate(ds_dict)


# ---------------------------------------------------------------------------
# Default timeframes for dimension_group fields
# ---------------------------------------------------------------------------

_DEFAULT_TIMEFRAMES = [
    "raw", "date", "week", "month", "quarter", "year",
]


# ---------------------------------------------------------------------------
# Main baseline builder (Decision 1)
# ---------------------------------------------------------------------------


def _strip_brackets(name: str) -> str:
    """Remove surrounding Tableau bracket notation."""
    if name.startswith("[") and name.endswith("]"):
        return name[1:-1]
    return name


def build_deterministic_baseline(
    ds: NormalizedDatasource,
) -> dict[str, Any]:
    """Build an ``EnrichedSemanticModel``-compatible dict from a
    ``NormalizedDatasource`` using only deterministic pipelines.

    No LLM calls are made.  Uses ``classify_field()`` for
    classification and ``translate_formula()`` for calculated fields.
    Field names are taken directly from ``ds.fields`` (already
    normalized by ``normalize_inventory``); no re-normalization occurs.

    Args:
        ds: A ``NormalizedDatasource`` from the ingest phase state.

    Returns:
        A dict that validates as ``EnrichedSemanticModel``.
    """
    field_schemas: list[dict[str, Any]] = []

    for nf in ds.fields:
        norm_name = nf.name
        cr = classify_field(nf, llm_enabled=False)
        mapping = map_category_to_lookml(cr.category, nf.datatype)

        if nf.formula is not None:
            # Calculated field: translate formula to SQL
            tr = translate_formula(nf.formula, llm_enabled=False)
            sql = tr.sql_candidate  # may be None

            if cr.category == "unsupported":
                mapping["lookml_type"] = "unsupported"
                mapping["needs_human_review"] = True

            field_schemas.append(_build_field_dict(
                norm_name=norm_name,
                original_name=nf.label,
                datatype=nf.datatype or "string",
                classification=cr,
                mapping=mapping,
                formula=nf.formula,
                sql=sql,
            ))
        else:
            # Regular field
            field_schemas.append(_build_field_dict(
                norm_name=norm_name,
                original_name=nf.label,
                datatype=nf.datatype or "string",
                classification=cr,
                mapping=mapping,
                formula=None,
                sql=f"${{TABLE}}.{norm_name}",
            ))

    view_name = normalize_identifier(ds.label or ds.name)

    if ds.db_schema and ds.table_name:
        sql_table_name = f"{ds.db_schema}.{ds.table_name}"
    elif ds.table_name:
        sql_table_name = ds.table_name
    else:
        sql_table_name = view_name

    return {
        "views": [{
            "name": view_name,
            "source_datasource": ds.label or ds.name,
            "sql_table_name": sql_table_name,
            "fields": field_schemas,
        }],
        "relationships": [],
        "warnings": [],
    }


def _build_field_dict(
    *,
    norm_name: str,
    original_name: str,
    datatype: str,
    classification: Any,
    mapping: dict[str, Any],
    formula: Optional[str],
    sql: Optional[str],
) -> dict[str, Any]:
    """Assemble a single ``FieldSchema``-compatible dict."""
    lookml_type = mapping["lookml_type"]
    needs_review = mapping.get("needs_human_review", False)

    # Override dimension → measure when SQL contains aggregate functions
    if lookml_type == "dimension" and _has_aggregate_function(sql):
        lookml_type = "measure"
        mapping = dict(mapping, lookml_type="measure",
                       measure_type="number")

    # Determine migration risk
    if lookml_type == "unsupported":
        risk = "high"
    elif classification.confidence < 0.6:
        risk = "medium"
    else:
        risk = "low"

    # Timeframes for dimension_group
    timeframes = None
    if lookml_type == "dimension_group":
        timeframes = list(_DEFAULT_TIMEFRAMES)

    # Measure type
    measure_type = mapping.get("measure_type")

    return {
        "name": norm_name,
        "original_name": original_name,
        "lookml_type": lookml_type,
        "datatype": datatype,
        "sql": sql,
        "label": original_name,
        "description": None,
        "migration_risk": risk,
        "confidence": classification.confidence,
        "reasoning": classification.reason,
        "needs_human_review": needs_review,
        "formula": formula,
        "primary_key": False,
        "hidden": False,
        "value_format_name": None,
        "timeframes": timeframes,
        "measure_type": measure_type,
    }
