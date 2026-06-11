"""Tableau formula translator: deterministic subset → SQL candidates."""
from __future__ import annotations

import re

from tableau_migrate.calculations.translation_result import TranslationResult
from tableau_migrate.calculations.lod_translator import (
    parse_simple_fixed_lod,
    generate_lod_sql,
)

# Sentinel patched in tests to detect accidental LLM calls
_llm_provider = None

# ---------------------------------------------------------------------------
# Pattern detection (reuse from classification)
# ---------------------------------------------------------------------------

_TABLE_CALC_RE = re.compile(
    r"\b(RUNNING_TOTAL|WINDOW_SUM|WINDOW_AVG|WINDOW_MIN|WINDOW_MAX"
    r"|RANK|RANK_UNIQUE|RANK_DENSE|RANK_MODIFIED|RANK_PERCENTILE"
    r"|INDEX|SIZE|FIRST|LAST|LOOKUP|PREVIOUS_VALUE"
    r"|SCRIPT_STR|SCRIPT_INT|SCRIPT_REAL|SCRIPT_BOOL)\s*\(",
    re.IGNORECASE,
)

_LOD_RE = re.compile(r"\{\s*(FIXED|INCLUDE|EXCLUDE)\b", re.IGNORECASE)

# SUM(x) / SUM(y)  aggregate ratio pattern
_AGG_RATIO_RE = re.compile(
    r"^SUM\(\s*(\[[^\]]+\])\s*\)\s*/\s*SUM\(\s*(\[[^\]]+\])\s*\)\s*$",
    re.IGNORECASE,
)

# SUM(x) / NULLIF(SUM(y), 0) — Tableau formula already has NULLIF protection
_AGG_RATIO_NULLIF_RE = re.compile(
    r"^SUM\(\s*(\[[^\]]+\])\s*\)\s*/\s*NULLIF\(\s*SUM\(\s*(\[[^\]]+\])\s*\)\s*,\s*0\s*\)\s*$",
    re.IGNORECASE,
)

# Simple row-level arithmetic:  [Field1] op [Field2]  (single operation)
_ROW_ARITH_RE = re.compile(
    r"^\s*(\[[^\]]+\])\s*([+\-*/])\s*(\[[^\]]+\])\s*$"
)

# Simple string concatenation:  [A] + "..." + [B]  (any combination)
_STRING_CONCAT_RE = re.compile(
    r'^((\[[^\]]+\]|"[^"]*")\s*\+\s*)+(\[[^\]]+\]|"[^"]*")\s*$'
)

# Multi-branch IF/ELSEIF/.../ELSE/END gate (checked before simple IF)
_IF_ELSEIF_RE = re.compile(
    r"^IF\b.+?\bELSEIF\b.+?\bEND\s*$",
    re.IGNORECASE | re.DOTALL,
)

# Simple IF/THEN/ELSE (non-nested)
_IF_THEN_ELSE_RE = re.compile(
    r"^IF\s+(.+?)\s+THEN\s+(.+?)\s+ELSE\s+(.+?)\s+END\s*$",
    re.IGNORECASE | re.DOTALL,
)

# IIF(condition, true_val, false_val [, null_val])
_IIF_RE = re.compile(
    r"^IIF\s*\(\s*(.+?)\s*,\s*(.+?)\s*,\s*(.+?)(?:\s*,\s*(.+?))?\s*\)\s*$",
    re.IGNORECASE | re.DOTALL,
)

# CASE [field] WHEN v1 THEN r1 ... [ELSE e] END
_CASE_WHEN_RE = re.compile(
    r"^CASE\s+(\[[^\]]+\])\s+((?:WHEN\s+.+?\s+THEN\s+.+?\s+)+)"
    r"(?:ELSE\s+(.+?)\s+)?END\s*$",
    re.IGNORECASE | re.DOTALL,
)
_WHEN_THEN_RE = re.compile(
    r"WHEN\s+(.+?)\s+THEN\s+(.+?)(?=\s+WHEN|\s+ELSE|\s+END|$)",
    re.IGNORECASE | re.DOTALL,
)

# DATEADD('part', n, [field])
_DATEADD_RE = re.compile(
    r"^DATEADD\s*\(\s*('[^']*')\s*,\s*(-?\d+)\s*,\s*(\[[^\]]+\])\s*\)\s*$",
    re.IGNORECASE,
)

# DATEDIFF('part', [start], [end])
_DATEDIFF_RE = re.compile(
    r"^DATEDIFF\s*\(\s*('[^']*')\s*,\s*(\[[^\]]+\])\s*,\s*(\[[^\]]+\])\s*\)\s*$",
    re.IGNORECASE,
)

# CONTAINS([field], "substring")
_CONTAINS_RE = re.compile(
    r'^CONTAINS\s*\(\s*(\[[^\]]+\])\s*,\s*"([^"]*)"\s*\)\s*$',
    re.IGNORECASE,
)

# LEFT([field], n) / RIGHT([field], n)
_LEFT_RE = re.compile(
    r"^LEFT\s*\(\s*(\[[^\]]+\])\s*,\s*(\d+)\s*\)\s*$",
    re.IGNORECASE,
)
_RIGHT_RE = re.compile(
    r"^RIGHT\s*\(\s*(\[[^\]]+\])\s*,\s*(\d+)\s*\)\s*$",
    re.IGNORECASE,
)

# ROUND([field], n)
_ROUND_RE = re.compile(
    r"^ROUND\s*\(\s*(\[[^\]]+\])\s*,\s*(\d+)\s*\)\s*$",
    re.IGNORECASE,
)

# ZN(AGG([field])) — composite: must precede simple AGG and simple ZN
_ZN_AGG_RE = re.compile(
    r"^ZN\s*\(\s*(SUM|AVG|MIN|MAX|COUNT|COUNTD)\s*\(\s*(\[[^\]]+\])\s*\)\s*\)\s*$",
    re.IGNORECASE,
)

# ZN([field]) — simple null-to-zero
_ZN_RE = re.compile(
    r"^ZN\s*\(\s*(\[[^\]]+\])\s*\)\s*$",
    re.IGNORECASE,
)

# ISNULL([field])
_ISNULL_RE = re.compile(
    r"^ISNULL\s*\(\s*(\[[^\]]+\])\s*\)\s*$",
    re.IGNORECASE,
)

# IFNULL([field], value_or_field)
_IFNULL_RE = re.compile(
    r'^IFNULL\s*\(\s*(\[[^\]]+\])\s*,\s*(.+?)\s*\)\s*$',
    re.IGNORECASE,
)

# SUM([f]) / AVG([f]) / MIN([f]) / MAX([f]) / COUNT([f]) / COUNTD([f])
_SIMPLE_AGG_RE = re.compile(
    r"^(SUM|AVG|MIN|MAX|COUNT|COUNTD)\s*\(\s*(\[[^\]]+\])\s*\)\s*$",
    re.IGNORECASE,
)

_SIMPLE_AGG_MAP = {
    "SUM": "SUM",
    "AVG": "AVG",
    "MIN": "MIN",
    "MAX": "MAX",
    "COUNT": "COUNT",
    "COUNTD": "COUNT(DISTINCT {col})",
}

# UPPER/LOWER/TRIM/LEN([field]) — single-arg string functions
_STRING_FUNC_RE = re.compile(
    r"^(UPPER|LOWER|TRIM|LEN)\s*\(\s*(\[[^\]]+\])\s*\)\s*$",
    re.IGNORECASE,
)

_STRING_FUNC_MAP = {
    "UPPER": "UPPER",
    "LOWER": "LOWER",
    "TRIM": "TRIM",
    "LEN": "LENGTH",
}

# REPLACE([field], "old", "new")
_REPLACE_RE = re.compile(
    r'^REPLACE\s*\(\s*(\[[^\]]+\])\s*,\s*"([^"]*)"\s*,\s*"([^"]*)"\s*\)\s*$',
    re.IGNORECASE,
)

# TODAY() / NOW()
_TODAY_RE = re.compile(r"^TODAY\s*\(\s*\)\s*$", re.IGNORECASE)
_NOW_RE = re.compile(r"^NOW\s*\(\s*\)\s*$", re.IGNORECASE)

# DATEPART('part', [field])
_DATEPART_RE = re.compile(
    r"^DATEPART\s*\(\s*'([^']*)'\s*,\s*(\[[^\]]+\])\s*\)\s*$",
    re.IGNORECASE,
)

_DATEPART_MAP = {
    "year": "YEAR",
    "quarter": "QUARTER",
    "month": "MONTH",
    "day": "DAY",
    "week": "WEEK",
    "hour": "HOUR",
    "minute": "MINUTE",
    "second": "SECOND",
}

# Tableau-only functions with no standard SQL equivalent
_TABLEAU_ONLY_FUNC_RE = re.compile(
    r"\b(DATEPARSE|MAKEDATE|MAKEDATETIME|MAKETIME)\s*\(",
    re.IGNORECASE,
)

# Valid SQL subset: only allows known-safe tokens (no raw SQL injection vectors)
_VALID_SQL_RE = re.compile(
    r"^[a-zA-Z0-9_\s\.\(\),'\"\+\-\*/=<>!%\|\&\^\~\n]+$"
)


def _field_name_to_sql(bracket_name: str) -> str:
    """Convert [Field Name] to a SQL column reference."""
    inner = bracket_name.strip("[]")
    return re.sub(r"[^a-z0-9_]", "_", inner.lower()).strip("_")


def _field_name_to_date_sql(bracket_name: str) -> str:
    """Convert [Date Field] to a LookML dimension_group _raw reference.

    Used in DATEDIFF/DATEADD to produce ${field_raw} rather than the bare
    column name, because date fields map to dimension_group in LookML and
    must be referenced with a timeframe suffix.
    """
    col = _field_name_to_sql(bracket_name)
    return f"{col}_raw"


_INVALID_SQL_RE = re.compile(r"<<<|>>>|--.*--|;.*;")


def _validate_sql(sql: str) -> bool:
    """Basic sanity check that a SQL string doesn't contain obvious garbage."""
    if _INVALID_SQL_RE.search(sql):
        return False
    return bool(_VALID_SQL_RE.match(sql.strip()))


def translate_formula(
    formula: str,
    llm_enabled: bool = False,
    parameters: dict[str, str] | None = None,
) -> TranslationResult:
    """Translate a Tableau calculated-field formula to a SQL candidate.

    Deterministic rules are applied first. LLM is only consulted when
    ``llm_enabled=True`` AND the formula is not table-calc/LOD (those remain
    unsupported regardless of LLM confidence).

    Args:
        formula: Raw Tableau formula string.
        llm_enabled: Whether the LLM provider may be called for ambiguous cases.

    Returns:
        A TranslationResult with status, optional SQL candidate, and metadata.
    """
    stripped = formula.strip()
    _params = parameters or {}

    # --- Hard-reject: table calculations (LLM cannot override) ---
    if _TABLE_CALC_RE.search(stripped):
        llm_suggestion = None
        if llm_enabled and _llm_provider is not None:
            raw = _llm_provider.suggest_translation(stripped)
            llm_suggestion = raw.get("sql")
        return TranslationResult(
            status="needs_human_review",
            sql_candidate=None,
            is_high_risk=True,
            reason=(
                "Formula contains a table calculation function; "
                "cannot be safely translated to SQL."
            ),
            llm_suggestion=llm_suggestion,
        )

    # --- LOD expressions: simple FIXED handled deterministically ---
    if _LOD_RE.search(stripped):
        parsed_lod = parse_simple_fixed_lod(stripped)
        if parsed_lod is not None:
            sql = generate_lod_sql(parsed_lod, parent_view="derived")
            return TranslationResult(
                status="supported",
                sql_candidate=sql,
                is_high_risk=False,
                reason="Simple FIXED LOD translated deterministically.",
            )
        return TranslationResult(
            status="needs_human_review",
            sql_candidate=None,
            is_high_risk=True,
            reason=(
                "Formula contains a LOD expression (FIXED/INCLUDE/EXCLUDE); "
                "high-risk, requires human review."
            ),
        )

    # --- Tableau-only functions (no SQL equivalent) ---
    m_tab = _TABLEAU_ONLY_FUNC_RE.search(stripped)
    if m_tab:
        func_name = m_tab.group(1).upper()
        return TranslationResult(
            status="needs_human_review",
            sql_candidate=None,
            is_high_risk=True,
            reason=(
                f"Formula contains Tableau-specific function "
                f"{func_name} which has no standard SQL equivalent."
            ),
        )

    # --- IIF(condition, true, false [, null_val]) ---
    m = _IIF_RE.match(stripped)
    if m:
        condition = _translate_condition(m.group(1).strip(), _params)
        true_val = _translate_value(m.group(2).strip(), _params)
        false_val = _translate_value(m.group(3).strip(), _params)
        null_val = m.group(4)
        if null_val is not None:
            null_val = _translate_value(null_val.strip(), _params)
            # Extract field from condition for IS NULL check
            field_m = re.match(r"(\[[^\]]+\])", m.group(1).strip())
            if field_m:
                field_sql = _field_name_to_sql(field_m.group(1))
            else:
                field_sql = condition.split()[0]
            sql = (
                f"CASE WHEN {field_sql} IS NULL THEN {null_val} "
                f"WHEN {condition} THEN {true_val} ELSE {false_val} END"
            )
        else:
            sql = (
                f"CASE WHEN {condition} THEN {true_val} ELSE {false_val} END"
            )
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="IIF expression translated to CASE WHEN.",
        )

    # --- CASE [field] WHEN ... END ---
    m = _CASE_WHEN_RE.match(stripped)
    if m:
        field_sql = _field_name_to_sql(m.group(1))
        when_block = m.group(2)
        else_clause = m.group(3)
        parts = [f"CASE {field_sql}"]
        for wm in _WHEN_THEN_RE.finditer(when_block):
            val = _translate_value(wm.group(1).strip(), _params)
            result_v = _translate_value(wm.group(2).strip(), _params)
            parts.append(f"WHEN {val} THEN {result_v}")
        if else_clause:
            parts.append(
                f"ELSE {_translate_value(else_clause.strip(), _params)}")
        parts.append("END")
        sql = " ".join(parts)
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="CASE/WHEN expression translated to SQL CASE.",
        )

    # --- DATEADD('part', n, [field]) ---
    m = _DATEADD_RE.match(stripped)
    if m:
        part = m.group(1)
        increment = m.group(2)
        field_sql = _field_name_to_sql(m.group(3))
        sql = f"DATEADD({part}, {increment}, {field_sql})"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="DATEADD translated to SQL DATEADD.",
        )

    # --- DATEDIFF('part', [start], [end]) ---
    m = _DATEDIFF_RE.match(stripped)
    if m:
        part = m.group(1)
        start_sql = _field_name_to_date_sql(m.group(2))
        end_sql = _field_name_to_date_sql(m.group(3))
        sql = f"DATEDIFF({part}, {start_sql}, {end_sql})"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="DATEDIFF translated to SQL DATEDIFF with _raw timeframe suffix.",
        )

    # --- CONTAINS([field], "substr") ---
    m = _CONTAINS_RE.match(stripped)
    if m:
        field_sql = _field_name_to_sql(m.group(1))
        substr = m.group(2)
        sql = f"{field_sql} LIKE '%{substr}%'"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="CONTAINS translated to SQL LIKE.",
        )

    # --- LEFT([field], n) ---
    m = _LEFT_RE.match(stripped)
    if m:
        field_sql = _field_name_to_sql(m.group(1))
        n = m.group(2)
        sql = f"LEFT({field_sql}, {n})"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="LEFT translated to SQL LEFT.",
        )

    # --- RIGHT([field], n) ---
    m = _RIGHT_RE.match(stripped)
    if m:
        field_sql = _field_name_to_sql(m.group(1))
        n = m.group(2)
        sql = f"RIGHT({field_sql}, {n})"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="RIGHT translated to SQL RIGHT.",
        )

    # --- ROUND([field], n) ---
    m = _ROUND_RE.match(stripped)
    if m:
        field_sql = _field_name_to_sql(m.group(1))
        n = m.group(2)
        sql = f"ROUND({field_sql}, {n})"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="ROUND translated to SQL ROUND.",
        )

    # --- Aggregate ratio: SUM(x) / NULLIF(SUM(y), 0) — already NULLIF-wrapped ---
    m = _AGG_RATIO_NULLIF_RE.match(stripped)
    if m:
        num = _field_name_to_sql(m.group(1))
        den = _field_name_to_sql(m.group(2))
        sql = f"SUM({num}) / NULLIF(SUM({den}), 0)"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="Aggregate ratio translated with NULLIF denominator protection.",
        )

    # --- Aggregate ratio: SUM(x) / SUM(y) ---
    m = _AGG_RATIO_RE.match(stripped)
    if m:
        num = _field_name_to_sql(m.group(1))
        den = _field_name_to_sql(m.group(2))
        sql = f"SUM({num}) / NULLIF(SUM({den}), 0)"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="Aggregate ratio translated with NULLIF denominator protection.",
        )

    # --- Multi-branch IF/ELSEIF/.../ELSE/END ---
    if _IF_ELSEIF_RE.match(stripped):
        sql = _translate_if_elseif(stripped, _params)
        if sql is not None:
            return TranslationResult(
                status="supported",
                sql_candidate=sql,
                reason="Multi-branch IF/ELSEIF translated to CASE WHEN.",
            )

    # --- Simple IF/THEN/ELSE ---
    m = _IF_THEN_ELSE_RE.match(stripped)
    if m:
        condition = _translate_condition(m.group(1).strip(), _params)
        then_val = _translate_value(m.group(2).strip(), _params)
        else_val = _translate_value(m.group(3).strip(), _params)
        sql = f"CASE WHEN {condition} THEN {then_val} ELSE {else_val} END"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="Simple IF/THEN/ELSE translated to CASE WHEN.",
        )

    # --- String concatenation ---
    if _STRING_CONCAT_RE.match(stripped):
        parts = re.split(r"\s*\+\s*", stripped)
        sql_parts = []
        for part in parts:
            part = part.strip()
            if part.startswith("["):
                if part in _params:
                    sql_parts.append(
                        f"{{% parameter {_params[part]} %}}"
                    )
                else:
                    sql_parts.append(_field_name_to_sql(part))
            else:
                sql_parts.append(part)
        sql = "CONCAT(" + ", ".join(sql_parts) + ")"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="String concatenation translated to CONCAT.",
        )

    # --- Row-level arithmetic: [A] op [B] ---
    m = _ROW_ARITH_RE.match(stripped)
    if m:
        left = _params.get(m.group(
            1)) and f"{{% parameter {_params[m.group(1)]} %}}" or _field_name_to_sql(m.group(1))
        op = m.group(2)
        right = _params.get(m.group(
            3)) and f"{{% parameter {_params[m.group(3)]} %}}" or _field_name_to_sql(m.group(3))
        sql = f"{left} {op} {right}"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="Simple row-level arithmetic translated directly.",
        )

    # --- ZN(AGG([field])) — must precede simple AGG and simple ZN ---
    m = _ZN_AGG_RE.match(stripped)
    if m:
        agg_func = m.group(1).upper()
        col = _field_name_to_sql(m.group(2))
        if agg_func == "COUNTD":
            inner = f"COUNT(DISTINCT {col})"
        else:
            inner = f"{agg_func}({col})"
        sql = f"COALESCE({inner}, 0)"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="ZN(AGG([field])) translated to COALESCE(AGG(col), 0).",
        )

    # --- ZN([field]) ---
    m = _ZN_RE.match(stripped)
    if m:
        col = _field_name_to_sql(m.group(1))
        return TranslationResult(
            status="supported",
            sql_candidate=f"COALESCE({col}, 0)",
            reason="ZN([field]) translated to COALESCE(col, 0).",
        )

    # --- ISNULL([field]) ---
    m = _ISNULL_RE.match(stripped)
    if m:
        col = _field_name_to_sql(m.group(1))
        return TranslationResult(
            status="supported",
            sql_candidate=f"{col} IS NULL",
            reason="ISNULL([field]) translated to col IS NULL.",
        )

    # --- IFNULL([field], value) ---
    m = _IFNULL_RE.match(stripped)
    if m:
        col = _field_name_to_sql(m.group(1))
        replacement = _translate_value(m.group(2).strip())
        return TranslationResult(
            status="supported",
            sql_candidate=f"COALESCE({col}, {replacement})",
            reason="IFNULL translated to COALESCE.",
        )

    # --- Simple aggregations: SUM/AVG/MIN/MAX/COUNT/COUNTD([field]) ---
    m = _SIMPLE_AGG_RE.match(stripped)
    if m:
        agg_func = m.group(1).upper()
        col = _field_name_to_sql(m.group(2))
        if agg_func == "COUNTD":
            sql = f"COUNT(DISTINCT {col})"
        else:
            sql = f"{agg_func}({col})"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason=f"{agg_func} translated to SQL aggregate.",
        )

    # --- Single-arg string functions: UPPER/LOWER/TRIM/LEN([field]) ---
    m = _STRING_FUNC_RE.match(stripped)
    if m:
        func = m.group(1).upper()
        col = _field_name_to_sql(m.group(2))
        sql_func = _STRING_FUNC_MAP[func]
        return TranslationResult(
            status="supported",
            sql_candidate=f"{sql_func}({col})",
            reason=f"{func} translated to SQL {sql_func}.",
        )

    # --- REPLACE([field], "old", "new") ---
    m = _REPLACE_RE.match(stripped)
    if m:
        col = _field_name_to_sql(m.group(1))
        old_val = m.group(2)
        new_val = m.group(3)
        sql = f"REPLACE({col}, '{old_val}', '{new_val}')"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason="REPLACE translated to SQL REPLACE with single-quoted literals.",
        )

    # --- TODAY() ---
    if _TODAY_RE.match(stripped):
        return TranslationResult(
            status="supported",
            sql_candidate="CURRENT_DATE()",
            reason="TODAY() translated to CURRENT_DATE().",
        )

    # --- NOW() ---
    if _NOW_RE.match(stripped):
        return TranslationResult(
            status="supported",
            sql_candidate="CURRENT_TIMESTAMP()",
            reason="NOW() translated to CURRENT_TIMESTAMP().",
        )

    # --- DATEPART('part', [field]) ---
    m = _DATEPART_RE.match(stripped)
    if m:
        part_key = m.group(1).lower()
        col = _field_name_to_sql(m.group(2))
        sql_part = _DATEPART_MAP.get(part_key)
        if sql_part is None:
            return TranslationResult(
                status="needs_human_review",
                sql_candidate=None,
                reason=f"DATEPART part '{part_key}' is not in the known mapping.",
            )
        sql = f"EXTRACT({sql_part} FROM {col})"
        return TranslationResult(
            status="supported",
            sql_candidate=sql,
            reason=f"DATEPART('{part_key}') translated to EXTRACT({sql_part} FROM ...).",
        )

    # --- LLM fallback for genuinely ambiguous supported-looking formulas ---
    if llm_enabled and _llm_provider is not None:
        raw = _llm_provider.suggest_translation(stripped)
        llm_sql = raw.get("sql", "")
        if llm_sql and _validate_sql(llm_sql):
            return TranslationResult(
                status="supported",
                sql_candidate=llm_sql,
                reason="LLM-suggested translation passed validation.",
            )
        return TranslationResult(
            status="needs_human_review",
            sql_candidate=None,
            reason="LLM suggestion failed SQL validation.",
            warning="LLM returned malformed or invalid SQL; field requires review.",
        )

    # --- Fallback ---
    return TranslationResult(
        status="needs_human_review",
        sql_candidate=None,
        reason="Formula could not be translated deterministically.",
    )


# ---------------------------------------------------------------------------
# Multi-branch IF/ELSEIF tokenizer
# ---------------------------------------------------------------------------

_BRANCH_KEYWORD_RE = re.compile(
    r"\b(IF|ELSEIF|ELSE|END)\b", re.IGNORECASE
)


def _translate_if_elseif(
    formula: str,
    parameters: dict[str, str] | None = None,
) -> str | None:
    """Translate IF/ELSEIF/.../ELSE/END to CASE WHEN/.../ELSE/END.

    Returns the SQL string on success, or None if parsing fails.
    """
    _params = parameters or {}
    tokens: list[tuple[str, int]] = [
        (m.group(1).upper(), m.start())
        for m in _BRANCH_KEYWORD_RE.finditer(formula)
    ]
    if len(tokens) < 3 or tokens[0][0] != "IF" or tokens[-1][0] != "END":
        return None

    parts: list[str] = ["CASE"]
    i = 0
    while i < len(tokens) - 1:  # skip END
        kw, pos = tokens[i]
        next_kw, next_pos = tokens[i + 1]

        if kw in ("IF", "ELSEIF"):
            # Body between this keyword and the next keyword
            body = formula[pos + len(kw):next_pos].strip()
            # Split on THEN
            then_idx = re.search(r"\bTHEN\b", body, re.IGNORECASE)
            if then_idx is None:
                return None
            condition = body[:then_idx.start()].strip()
            value = body[then_idx.end():].strip()
            parts.append(
                f"WHEN {_translate_condition(condition, _params)} "
                f"THEN {_translate_value(value, _params)}"
            )
        elif kw == "ELSE":
            body = formula[pos + len(kw):next_pos].strip()
            parts.append(f"ELSE {_translate_value(body, _params)}")
        i += 1

    parts.append("END")
    return " ".join(parts)


def _translate_condition(
    expr: str,
    parameters: dict[str, str] | None = None,
) -> str:
    """Lightly translate a Tableau condition expression to SQL."""
    _params = parameters or {}

    def _replace_ref(m: re.Match) -> str:
        bracket = f"[{m.group(1)}]"
        if bracket in _params:
            return f"{{% parameter {_params[bracket]} %}}"
        return _field_name_to_sql(bracket)

    result = re.sub(r"\[([^\]]+)\]", _replace_ref, expr)
    # Convert Tableau double-quoted strings to SQL single-quoted strings
    result = re.sub(r'"([^"]*)"', r"'\1'", result)
    return result


def _translate_value(
    expr: str,
    parameters: dict[str, str] | None = None,
) -> str:
    """Translate a THEN/ELSE value: field ref or quoted string."""
    _params = parameters or {}
    expr = expr.strip()
    if expr.startswith("["):
        if expr in _params:
            return f"{{% parameter {_params[expr]} %}}"
        return _field_name_to_sql(expr)
    # Convert Tableau double-quoted strings to SQL single-quoted strings
    if expr.startswith('"') and expr.endswith('"'):
        return "'" + expr[1:-1] + "'"
    return expr
