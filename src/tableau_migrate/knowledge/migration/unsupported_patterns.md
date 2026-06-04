# Unsupported Tableau Patterns

## Overview

This is the definitive list of Tableau patterns that **cannot be automatically migrated to LookML**. For each pattern, the reason for unsupported status and recommended action are provided.

Fields or calculations matching these patterns should be classified as `unsupported` with `migration_risk: high` and flagged as `needs_human_review`.

---

## 1. All Table Calculation Functions

**Functions:** `RUNNING_SUM`, `RUNNING_TOTAL`, `RUNNING_AVG`, `RUNNING_COUNT`, `RUNNING_MIN`, `RUNNING_MAX`, `WINDOW_SUM`, `WINDOW_AVG`, `WINDOW_MIN`, `WINDOW_MAX`, `WINDOW_COUNT`, `WINDOW_MEDIAN`, `WINDOW_PERCENTILE`, `RANK`, `RANK_UNIQUE`, `RANK_DENSE`, `RANK_MODIFIED`, `RANK_PERCENTILE`, `INDEX`, `FIRST`, `LAST`, `LOOKUP`, `PREVIOUS_VALUE`, `SIZE`, `TOTAL`

**Why unsupported:**
Table calculations execute on the query result set in Tableau's visualization engine, not in the database. They depend on the current view's addressing (which dimensions are on the view and their order) and partitioning (scope restart). These concepts do not exist in SQL or in LookML's query generation model.

**LookML cannot generate SQL that replicates the viz-level computation because the SQL runs before any view layout is known.**

**Recommended action:**
1. Mark the field as `unsupported`.
2. Document the business question the calculation was answering.
3. In the migration notes, suggest the nearest LookML approximation (if any):
   - Fixed-partition RANK → derived table with `RANK() OVER (ORDER BY ...)`
   - Running total with fixed date order → derived table with `SUM() OVER (ORDER BY date)`
   - Note that the approximation requires a fixed ordering, unlike Tableau's view-dependent version.

---

## 2. INCLUDE and EXCLUDE LOD Expressions

**Syntax:** `{ INCLUDE [dim] : AGG([measure]) }`, `{ EXCLUDE [dim] : AGG([measure]) }`

**Why unsupported:**
- INCLUDE LOD changes the granularity relative to the current view. The granularity is view-dependent and unknown at SQL generation time.
- EXCLUDE LOD removes a dimension from the computation relative to the current view. Again, view-dependent.

Unlike FIXED LOD (which specifies an absolute grain), INCLUDE and EXCLUDE are relative to whatever is currently in the view. LookML generates SQL once and cannot adapt to the view's current state.

**Recommended action:**
- For INCLUDE: If the intent can be expressed as a subquery at a specific grain, document the grain and consider a derived table. Flag for manual implementation.
- For EXCLUDE: If the excluded dimension is known (e.g., always excludes [Month] to get a year total), consider an all-time aggregate measure. Otherwise, flag for manual review.

---

## 3. Nested LOD Expressions

**Example:** `{ FIXED [Category] : AVG({ FIXED [Product] : SUM([Sales]) }) }`

**Why unsupported:**
Nested LODs require nested subqueries that reference each other's output. While possible in SQL, the complexity is high and the correct translation depends on the exact data model. Automatic migration would require understanding the full join graph and verifying cardinality at each level.

**Recommended action:** Flag as `needs_human_review`. Document the formula for manual SQL translation.

---

## 4. SCRIPT_* Functions (Analytics Extensions)

**Functions:** `SCRIPT_REAL`, `SCRIPT_STR`, `SCRIPT_INT`, `SCRIPT_BOOL`

**Why unsupported:**
These functions pass expressions to an external analytics extension (R, Python via TabPy, or other). The computation runs outside Tableau's normal query engine. There is no equivalent in LookML or SQL.

**Recommended action:** Flag as `unsupported`. The user will need to either:
- Precompute the result in the database (materialized column or PDT).
- Use Looker's extensions or embedded analytics for the same capability.

---

## 5. Dynamic Calculated Sets

**What it is:** Tableau "sets" with dynamic conditions (Top N sets, condition-based sets that update when data changes).

**Why unsupported:**
Dynamic sets in Tableau recompute based on the current data and filter context. A "Top 10 Customers" set is recalculated on each render. LookML generates static SQL; there is no equivalent of a dynamic, view-context-aware set.

**Partial workaround for static conditions:**
- Condition-based sets with fixed conditions (e.g., "customers with revenue > 1000") → `type: yesno` dimension.
- Top N: Requires a derived table with `RANK() OVER (ORDER BY ...)` and a filter — workable but approximates the behavior.

**Recommended action:** For dynamic sets, flag as partially unsupported and document the logic.

---

## 6. Parameters Used as Data Sources

**What it is:** Tableau parameters used to switch between different data sources or database tables entirely.

**Why unsupported:**
Changing the underlying table based on a user parameter is not possible in LookML without creating separate views and explores for each option.

**Recommended action:** Create separate explores for each data source option. Document which parameter values map to which explores.

---

## 7. Tableau-Specific Geographic Roles

**What it is:** Tableau's built-in geographic roles that automatically geocode fields (Country, State/Province, City, ZIP Code, Latitude, Longitude, NUTS Europe codes).

**Why unsupported (automatic geocoding):**
The automatic geocoding (e.g., "New York" → lat/lon) is a Tableau built-in feature. LookML does not geocode; it requires explicit lat/lon data or map layer configurations.

**What is supported:**
- ZIP code fields → `type: zipcode` in LookML (Looker has built-in ZIP map support).
- Explicit lat/lon fields → `type: location` in LookML.
- Country/state/city as string dimensions for Looker's map visualizations.

**Recommended action:** For fields using Tableau's automatic geocoding, flag for manual configuration. If the underlying data has explicit coordinates, use `type: location`.

---

## 8. Tableau Actions (Filter Actions, URL Actions, Set Actions)

**What it is:** Tableau's interactive actions that allow dashboards to communicate (click one chart to filter another, etc.).

**Why unsupported:**
Actions are a Looker/Looker Studio visualization feature, not a LookML semantic layer concern. LookML generates the data layer, not the dashboard behavior.

**Recommended action:** Document all actions separately as a guide for dashboard recreation in Looker. Not part of the LookML migration.

---

## 9. Context Filters Affecting LOD Evaluation

**What it is:** Tableau context filters change the scope for LOD expressions. FIXED LODs respect context filters, while other LODs and table calculations do not.

**Why unsupported:**
The filter context is a runtime concept in Tableau that cannot be replicated in LookML's static schema definition.

**Recommended action:** Flag affected fields for manual review. The business intent of the context filter must be understood to implement the correct LookML pattern.

---

## Detection Patterns (for Classification)

The following formula patterns indicate UNSUPPORTED fields:

| Pattern to Detect | Unsupported Reason |
|---|---|
| `RUNNING_SUM(`, `RUNNING_TOTAL(` | Table calculation |
| `WINDOW_SUM(`, `WINDOW_AVG(`, `WINDOW_` | Table calculation |
| `RANK(`, `RANK_UNIQUE(`, `RANK_DENSE(` | Table calculation |
| `INDEX()`, `FIRST()`, `LAST()` | Table calculation |
| `LOOKUP(`, `PREVIOUS_VALUE(` | Table calculation |
| `SIZE()`, `TOTAL(` | Table calculation |
| `SCRIPT_REAL(`, `SCRIPT_STR(`, `SCRIPT_` | Analytics extension |
| `{ INCLUDE `, `{ EXCLUDE ` | LOD expression (INCLUDE/EXCLUDE) |
| `{ FIXED.*{.*FIXED` | Nested LOD expression |
