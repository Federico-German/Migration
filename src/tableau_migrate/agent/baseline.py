"""Deterministic baseline builder.

Bridges the gap between inventory models and EnrichedSemanticModel
by using existing deterministic pipelines (normalize, classify, translate)
without any LLM calls.
"""
from __future__ import annotations

from typing import Any, Optional

from tableau_migrate.calculations.lod_translator import (
    LodParseResult,
    _agg_alias,
    generate_lod_sql,
    generate_lod_view_name,
    parse_simple_fixed_lod,
)
from tableau_migrate.calculations.translator import translate_formula
from tableau_migrate.classification.rules import classify_field
from tableau_migrate.inventory.models import DatasourceInventory
from tableau_migrate.lookml.agg_utils import _has_aggregate_function
from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField
from tableau_migrate.semantic.normalize import normalize_identifier


# ---------------------------------------------------------------------------
# Measure-type inference (mirrors lookml/renderer.py _MEASURE_TYPE_MAP)
# ---------------------------------------------------------------------------

_MEASURE_TYPE_MAP: dict[str, str] = {
    "integer": "sum",
    "real": "sum",
    "string": "count_distinct",
}

_AGGREGATION_TO_MEASURE_TYPE: dict[str, str] = {
    "sum": "sum",
    "count": "count",
    "avg": "average",
    "average": "average",
    "min": "min",
    "max": "max",
    "countd": "count_distinct",
    "count_distinct": "count_distinct",
    "median": "median",
    "stdev": "number",
    "var": "number",
}


def _infer_measure_type(
    datatype: Optional[str],
    aggregation: Optional[str] = None,
    name: Optional[str] = None,
) -> str:
    """Return the LookML measure type using a three-tier cascade.

    Tier 1: Tableau XML ``aggregation`` attribute (highest priority).
    Tier 2: Field name heuristics (``*_count``, ``avg_*``, etc.).
    Tier 3: Datatype fallback (current behaviour, last resort).
    """
    # Tier 1: aggregation attribute
    if aggregation is not None:
        mapped = _AGGREGATION_TO_MEASURE_TYPE.get(aggregation.lower())
        if mapped is not None:
            return mapped

    # Tier 2: name heuristics
    if name is not None:
        n = name.lower()
        if n.endswith("_count") or n == "count":
            return "count"
        if n.startswith("avg_") or n.endswith("_avg") or n == "avg":
            return "average"
        if n.endswith("_min") or n == "min":
            return "min"
        if n.endswith("_max") or n == "max":
            return "max"

    # Tier 3: datatype fallback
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
    "lod_expression": {
        "lookml_type": "derived_table",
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
    aggregation: Optional[str] = None,
    name: Optional[str] = None,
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
        result["measure_type"] = _infer_measure_type(
            datatype, aggregation=aggregation, name=name
        )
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
# Primary key detection (Decision 4)
# ---------------------------------------------------------------------------


def _pk_score(name: str) -> int:
    """Return a priority score for a potential primary key field name.

    3 = exact 'id', 2 = ends with '_id', 1 = other patterns, 0 = no match.
    """
    n = name.lower()
    if n == "id":
        return 3
    if n.endswith("_id"):
        return 2
    if n.endswith("_key") or n in ("pk", "record_id", "unique_id"):
        return 1
    return 0


def _detect_primary_key(
    field_schemas: list[dict[str, Any]],
) -> Optional[str]:
    """Scan field_schemas and return the best PK candidate name, or None.

    Only considers fields with ``lookml_type == "dimension"`` and
    ``datatype in ("integer", "string")``.  Highest score wins; ties
    broken by shortest name.
    """
    candidates = [
        f for f in field_schemas
        if f.get("lookml_type") == "dimension"
        and f.get("datatype", "").lower() in ("integer", "string")
        and _pk_score(f["name"]) > 0
    ]
    if not candidates:
        return None
    winner = max(
        candidates,
        key=lambda f: (_pk_score(f["name"]), -len(f["name"])),
    )
    return winner["name"]


# ---------------------------------------------------------------------------
# Main baseline builder (Decision 1)
# ---------------------------------------------------------------------------


def _strip_brackets(name: str) -> str:
    """Remove surrounding Tableau bracket notation."""
    if name.startswith("[") and name.endswith("]"):
        return name[1:-1]
    return name


def _build_lod_derived_view(
    parsed: LodParseResult,
    view_name: str,
    parent_view: str,
    source_datasource: str,
) -> dict[str, Any]:
    """Build a ViewSchema-compatible dict for a FIXED LOD derived table."""
    sql = generate_lod_sql(parsed, parent_view)
    agg_alias = _agg_alias(parsed.aggregate_fn, parsed.measure)

    dim_fields = []
    for i, dim in enumerate(parsed.dimensions):
        dim_fields.append({
            "name": dim,
            "original_name": parsed.raw_dimensions[i],
            "lookml_type": "dimension",
            "datatype": "string",
            "sql": f"${{TABLE}}.{dim}",
            "label": parsed.raw_dimensions[i],
            "description": None,
            "migration_risk": "low",
            "confidence": 1.0,
            "reasoning": "FIXED LOD dimension (deterministic pre-pass)",
            "needs_human_review": False,
            "formula": None,
            "primary_key": i == 0,
            "hidden": False,
            "value_format_name": None,
            "timeframes": None,
            "measure_type": None,
            "is_parameter": False,
            "param_type": None,
            "param_default": None,
            "param_allowed_values": None,
        })

    agg_field = {
        "name": agg_alias,
        "original_name": agg_alias.replace("_", " ").title(),
        "lookml_type": "dimension",
        "datatype": "real",
        "sql": f"${{TABLE}}.{agg_alias}",
        "label": agg_alias.replace("_", " ").title(),
        "description": None,
        "migration_risk": "low",
        "confidence": 1.0,
        "reasoning": "FIXED LOD aggregate (deterministic pre-pass)",
        "needs_human_review": False,
        "formula": None,
        "primary_key": False,
        "hidden": False,
        "value_format_name": None,
        "timeframes": None,
        "measure_type": None,
        "is_parameter": False,
        "param_type": None,
        "param_default": None,
        "param_allowed_values": None,
    }

    return {
        "name": view_name,
        "source_datasource": source_datasource,
        "sql_table_name": None,
        "fields": dim_fields + [agg_field],
        "hierarchies": [],
        "_derived_table_sql": sql,
    }


def build_deterministic_baseline(
    ds: NormalizedDatasource,
    parameter_context: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build an ``EnrichedSemanticModel``-compatible dict from a
    ``NormalizedDatasource`` using only deterministic pipelines.

    No LLM calls are made.  Uses ``classify_field()`` for
    classification and ``translate_formula()`` for calculated fields.
    Field names are taken directly from ``ds.fields`` (already
    normalized by ``normalize_inventory``); no re-normalization occurs.

    Simple FIXED LOD fields are expanded deterministically into derived
    table views and relationships before the LLM ReAct loop.

    Args:
        ds: A ``NormalizedDatasource`` from the ingest phase state.

    Returns:
        A dict that validates as ``EnrichedSemanticModel``.
    """
    _params = parameter_context or {}
    field_schemas: list[dict[str, Any]] = []
    derived_views: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []

    # Resolve parent view name up-front (needed for LOD SQL generation)
    parent_view_name = normalize_identifier(ds.label or ds.name)

    for nf in ds.fields:
        norm_name = nf.name

        # Parameter fields: emit parameter metadata, skip classification
        if nf.is_parameter:
            field_schemas.append(_build_parameter_field_dict(nf))
            continue

        # Bin fields: emit bin-specific metadata without formula translation
        if nf.calculation_class == "bin":
            field_schemas.append(_build_bin_field_dict(nf, _params))
            continue

        cr = classify_field(nf, llm_enabled=False)
        mapping = map_category_to_lookml(
            cr.category, nf.datatype,
            aggregation=nf.aggregation, name=norm_name,
        )

        if nf.formula is not None:
            # --- Deterministic FIXED LOD pre-pass ---
            if cr.category == "lod_expression":
                parsed_lod = parse_simple_fixed_lod(nf.formula)
                if parsed_lod is not None:
                    dv_name = generate_lod_view_name(
                        parent_view_name, parsed_lod
                    )
                    agg_alias = _agg_alias(
                        parsed_lod.aggregate_fn, parsed_lod.measure
                    )
                    join_field = ", ".join(parsed_lod.dimensions)
                    source_ds = ds.label or ds.name

                    derived_views.append(_build_lod_derived_view(
                        parsed_lod, dv_name, parent_view_name, source_ds
                    ))
                    relationships.append({
                        "left_view": parent_view_name,
                        "right_view": dv_name,
                        "join_field": join_field,
                        "relationship": "many_to_one",
                        "confidence": 1.0,
                        "reasoning": (
                            "Simple FIXED LOD translated deterministically."
                        ),
                    })

                    # Reclassify original field as dimension referencing derived view
                    field_schemas.append({
                        "name": norm_name,
                        "original_name": nf.label,
                        "lookml_type": "dimension",
                        "datatype": nf.datatype or "real",
                        "sql": f"${{{dv_name}.{agg_alias}}}",
                        "label": nf.label,
                        "description": None,
                        "migration_risk": "low",
                        "confidence": 1.0,
                        "reasoning": (
                            "Simple FIXED LOD translated deterministically."
                        ),
                        "needs_human_review": False,
                        "formula": nf.formula,
                        "primary_key": False,
                        "hidden": False,
                        "value_format_name": None,
                        "timeframes": None,
                        "measure_type": None,
                        "is_parameter": False,
                        "param_type": None,
                        "param_default": None,
                        "param_allowed_values": None,
                    })
                    continue

            # Calculated field: translate formula to SQL
            tr = translate_formula(
                nf.formula, llm_enabled=False, parameters=_params
            )
            sql = tr.sql_candidate  # may be None

            if cr.category == "unsupported":
                mapping["lookml_type"] = "unsupported"
                mapping["needs_human_review"] = True
            elif tr.status == "needs_human_review":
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

    # Detect and set primary key
    pk_name = _detect_primary_key(field_schemas)
    if pk_name is not None:
        for fs in field_schemas:
            if fs["name"] == pk_name:
                fs["primary_key"] = True
                break

    all_params = bool(ds.fields) and all(f.is_parameter for f in ds.fields)
    if ds.custom_sql:
        sql_table_name = None
    elif all_params:
        sql_table_name = None
    elif ds.db_schema and ds.table_name:
        sql_table_name = f"{ds.db_schema}.{ds.table_name}"
    elif ds.table_name:
        sql_table_name = ds.table_name
    else:
        sql_table_name = parent_view_name

    hierarchy_schemas = [
        {
            "name": h.name,
            "label": h.label,
            "field_names": list(h.field_names),
        }
        for h in ds.hierarchies
    ]

    parent_view: dict[str, Any] = {
        "name": parent_view_name,
        "source_datasource": ds.label or ds.name,
        "sql_table_name": sql_table_name,
        "fields": field_schemas,
        "hierarchies": hierarchy_schemas,
    }
    if ds.custom_sql:
        parent_view["_custom_sql"] = ds.custom_sql

    return {
        "views": [parent_view] + derived_views,
        "relationships": relationships,
        "warnings": [],
    }


def _build_bin_field_dict(
    nf: NormalizedField,
    parameter_context: dict[str, str],
) -> dict[str, Any]:
    """Build a FieldSchema-compatible dict for a bin NormalizedField."""
    if nf.bin_size_parameter is not None:
        # Dynamic bin: liquid SQL using FLOOR/parameter
        param_name = normalize_identifier(
            _strip_brackets(nf.bin_size_parameter.split(".")[-1])
        )
        source = normalize_identifier(
            _strip_brackets(nf.formula or nf.name)
        )
        sql = (
            f"FLOOR(${{TABLE}}.{source} / "
            f"{{% parameter {param_name} %}}) * "
            f"{{% parameter {param_name} %}}"
        )
    else:
        source = normalize_identifier(
            _strip_brackets(nf.formula or nf.name)
        )
        sql = f"${{TABLE}}.{source}"

    return {
        "name": nf.name,
        "original_name": nf.label,
        "lookml_type": "dimension",
        "datatype": nf.datatype or "integer",
        "sql": sql,
        "label": nf.label,
        "description": None,
        "migration_risk": "low",
        "confidence": 1.0,
        "reasoning": "bin",
        "needs_human_review": False,
        "formula": nf.formula,
        "primary_key": False,
        "hidden": False,
        "value_format_name": None,
        "timeframes": None,
        "measure_type": None,
        "is_parameter": False,
        "param_type": None,
        "param_default": None,
        "param_allowed_values": None,
        "calculation_class": nf.calculation_class,
        "bin_size": nf.bin_size,
        "bin_size_parameter": nf.bin_size_parameter,
        "bin_peg": nf.bin_peg,
    }


def _build_parameter_field_dict(nf: NormalizedDatasource) -> dict[str, Any]:
    """Build a FieldSchema-compatible dict for a parameter NormalizedField."""
    return {
        "name": nf.name,
        "original_name": nf.label,
        "lookml_type": "parameter",
        "datatype": nf.datatype or "string",
        "sql": None,
        "label": nf.label,
        "description": None,
        "migration_risk": "low",
        "confidence": 1.0,
        "reasoning": "parameter",
        "needs_human_review": False,
        "formula": None,
        "primary_key": False,
        "hidden": False,
        "value_format_name": None,
        "timeframes": None,
        "measure_type": None,
        "is_parameter": True,
        "param_type": nf.datatype,
        "param_default": nf.param_default_value,
        "param_allowed_values": (
            list(nf.param_allowed_values)
            if nf.param_allowed_values else None
        ),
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
    # AND the result type is numeric. String-returning fields (e.g.
    # CASE WHEN SUM(...) THEN 'Yes') cannot be promoted to measure
    # (LookML measure does not support type: string) and cannot be
    # kept as a dimension (aggregate SQL is invalid in dimension blocks).
    # Mark them unsupported so the generator emits a # TODO comment
    # instead of producing invalid LookML that triggers a retry loop.
    _is_numeric_dt = (datatype or "string").lower() in (
        "real", "integer", "number"
    )
    if lookml_type == "dimension" and _has_aggregate_function(sql):
        if _is_numeric_dt:
            lookml_type = "measure"
            mapping = dict(mapping, lookml_type="measure",
                           measure_type="number")
        else:
            lookml_type = "unsupported"
            needs_review = True
            mapping = dict(mapping, lookml_type="unsupported",
                           needs_human_review=True)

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

    # count measures do not use sql: in LookML; clear it to avoid
    # the LLM misinterpreting a column reference as type: sum.
    if measure_type == "count":
        sql = None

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
        "is_parameter": False,
        "param_type": None,
        "param_default": None,
        "param_allowed_values": None,
    }
