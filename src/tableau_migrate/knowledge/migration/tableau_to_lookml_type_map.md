# Tableau to LookML Type Mapping

## Overview

This reference provides a comprehensive mapping from Tableau field types, roles, and calculation patterns to LookML field types. Use this during the classification (analyze) phase to determine the correct LookML representation for each Tableau field.

---

## Primary Type Mapping

### By Tableau Data Type

| Tableau Type | Field Role | LookML Field Type | LookML Dimension/Measure |
|---|---|---|---|
| STRING | Dimension | `type: string` | dimension |
| INTEGER | Dimension / ID | `type: number` | dimension |
| INTEGER | Primary Key | `type: number` + `primary_key: yes` | dimension |
| INTEGER | Measure/Count | `type: count` or `type: sum` | measure |
| REAL | Dimension | `type: number` | dimension |
| REAL | Sum metric | `type: sum` | measure |
| REAL | Average metric | `type: average` | measure |
| REAL | Ratio metric | `type: number` | measure |
| DATE | Any | `dimension_group` + `type: time` + `datatype: date` | dimension_group |
| DATETIME | Any | `dimension_group` + `type: time` | dimension_group |
| BOOLEAN | Any | `type: yesno` | dimension |

---

## By Tableau Field Role

### Dimensions (non-aggregate)

| Tableau Pattern | LookML Type | Notes |
|---|---|---|
| Plain string column | `type: string` | Most common |
| Plain numeric column used as label/ID | `type: number` | Add `primary_key: yes` if it's a PK |
| Boolean column | `type: yesno` | |
| Date column | `dimension_group` `type: time` `datatype: date` | |
| Datetime/timestamp column | `dimension_group` `type: time` | |
| Calculated string (IF/CASE) | `type: string` | SQL is the CASE WHEN expression |
| Calculated boolean (IIF/ISNULL/comparison) | `type: yesno` | |
| Calculated number (arithmetic, no aggregation) | `type: number` | Row-level calculation |
| Tableau bin | `type: tier` | Specify `tiers: [...]` |
| Geographic field (lat/lon) | `type: location` | |
| ZIP/postal code | `type: zipcode` | |

---

### Measures (aggregate)

| Tableau Aggregation Pattern | LookML Measure Type | Notes |
|---|---|---|
| `SUM([field])` | `type: sum` | Direct mapping |
| `COUNT([field])` or `COUNT()` | `type: count` | Omit `sql` for row count |
| `COUNTD([field])` / `COUNT(DISTINCT [field])` | `type: count_distinct` | Requires `sql` |
| `AVG([field])` | `type: average` | |
| `MIN([field])` | `type: min` | |
| `MAX([field])` | `type: max` | |
| `SUM(x) / SUM(y)` (ratio) | `type: number` | Reference two sum measures |
| `SUM(x) / COUNT(y)` (per-unit) | `type: number` | Reference sum and count measures |
| `STDEV([field])` | `type: number` + custom SQL | No native LookML type |
| `VAR([field])` | `type: number` + custom SQL | No native LookML type |
| `MEDIAN([field])` | `type: median` | DB support required |
| Conditional sum: `SUM(IF cond THEN x ELSE 0)` | `type: sum` with CASE in sql | Or `filters:` parameter |

---

## Decision Criteria for Ambiguous Fields

### "Is this a dimension or measure?"

Use this decision tree:

```
Is the field an aggregation (SUM, COUNT, AVG, etc.)?
  → YES: Measure
  → NO: Does the field make sense to GROUP BY?
    → YES: Dimension
    → NO: Is it a calculated value referencing aggregates?
      → YES: Measure (type: number)
      → NO: Dimension
```

### "Which measure type?"

```
Does the formula use SUM?
  → YES: Is it a ratio (SUM/SUM)?
    → YES: type: number (with two hidden sum measures)
    → NO: type: sum

Does the formula use COUNT?
  → With DISTINCT? → type: count_distinct
  → Without? → type: count

Does the formula use AVG? → type: average
Does the formula use MIN/MAX? → type: min / type: max
Is it a complex formula combining aggregates? → type: number
```

### "String or number dimension?"

```
Does the field contain text values? → type: string
Is the field a code/ID used for joining? → type: number (or string if alphanumeric)
Is the field numeric but represents a category? → type: string (with sql: CAST(... AS VARCHAR))
Does the field represent a quantity or measurement? → measure (likely type: sum)
```

---

## Special Patterns

### Tableau Calculated Field with Mixed Aggregation and Row-Level Logic

Example: `[Sales] * [Discount Rate]` (row-level, no aggregation)
→ LookML: `dimension: type: number` with `sql: ${TABLE}.sales * ${TABLE}.discount_rate`

Then to aggregate it:
→ LookML: `measure: type: sum` with `sql: ${TABLE}.sales * ${TABLE}.discount_rate`

### Tableau Calculated Field Used as Both Dimension and Measure

Sometimes the same calculated field is used in Tableau as both a dimension (to group by) and as part of an aggregation. In LookML, create both:
- A `dimension` for the row-level value.
- A `measure` that aggregates the dimension's SQL.

### Tableau Parameter References

Tableau formula: `[Sales] >= [Threshold Parameter]`
LookML approach: `parameter` field + `{% parameter %}` liquid variable in dimension SQL.

### Tableau LOD Expressions

See `lod_expressions.md` for full guidance. Summary:
- FIXED LOD → derived table + join (HIGH RISK)
- INCLUDE/EXCLUDE LOD → `needs_human_review`
- Nested LOD → `needs_human_review`

### Tableau Table Calculations

See `table_calculation_functions.md`. All table calculations → `UNSUPPORTED`.

---

## Value Format Mappings

| Tableau Format | LookML `value_format_name` |
|---|---|
| Currency ($) | `usd` |
| Percent (%) | `percent_2` |
| Integer | `decimal_0` |
| Decimal (2 places) | `decimal_2` |
| Large numbers (#,###) | `decimal_0` |
| Date (auto) | handled by dimension_group timeframes |

---

## Field Classification Confidence Guide

When classifying fields, assign confidence as follows:

| Confidence | Situation |
|---|---|
| 0.95–1.0 | Plain column with clear type, or simple aggregation (SUM/COUNT/AVG) |
| 0.8–0.94 | Calculated field with standard SQL functions (IF/CASE, ZN, string ops) |
| 0.6–0.79 | Complex formula, multi-step calculation, or FIXED LOD |
| 0.4–0.59 | INCLUDE/EXCLUDE LOD, or formula with ambiguous aggregation level |
| 0.0–0.39 | Table calculation, nested LOD, or formula referencing parameters |

Fields with confidence < 0.6 should be flagged for human review in assisted mode.
