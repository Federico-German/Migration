# Tableau Table Calculation Functions

## Overview

**Migration Status: UNSUPPORTED**

Table calculations in Tableau operate on the result set of a query *after* the data is retrieved, at visualization time. They depend on the current view's partitioning and addressing (which dimensions are in the view, their order, and scope). Because LookML is a semantic layer that generates SQL, there is no equivalent concept: LookML cannot replicate viz-level computation.

**Why unsupported:** Table calculations run in Tableau Desktop/Server against the query result set, not against the database. They use "addressing" (which marks to compute across) and "partitioning" (which marks define the scope). These concepts have no equivalent in SQL or LookML.

**Recommended action:** Flag as `UNSUPPORTED`. In the migration notes, explain the business intent of the calculation so an analyst can manually recreate it in Looker using explores, custom measures, or liquid variables.

---

## RUNNING_TOTAL / RUNNING_SUM

**Syntax:** `RUNNING_SUM(SUM([Sales]))`, `RUNNING_TOTAL(SUM([Sales]))`

**Semantics:** Cumulative sum of an aggregate expression from the first row to the current row, using the current view's addressing.

**SQL Equivalent:** Approximately `SUM(sales) OVER (ORDER BY date ROWS UNBOUNDED PRECEDING)` — but only if the ordering is fixed and known, which it isn't in Tableau's viz-level model.

**LookML Equivalent:** None. Running totals in Looker require window functions in a derived table or SQL-based dimension.

**Migration Risk:** UNSUPPORTED

**Notes:** If the underlying intent is a running total ordered by a specific dimension (e.g., date), this can be recreated as a PDT with a window function. Document the assumed ordering.

---

## WINDOW_SUM

**Syntax:** `WINDOW_SUM(SUM([Sales]), [start], [end])`

**Semantics:** Sum of an aggregate over a window of rows defined by start/end offsets from the current row.

**LookML Equivalent:** None.

**Migration Risk:** UNSUPPORTED

**Notes:** Window partitioning is view-dependent. Cannot be replicated in LookML without knowing the exact viz layout.

---

## WINDOW_AVG

**Syntax:** `WINDOW_AVG(SUM([Sales]), [start], [end])`

**Semantics:** Average of an aggregate over a window of rows.

**LookML Equivalent:** None.

**Migration Risk:** UNSUPPORTED

---

## WINDOW_MIN / WINDOW_MAX / WINDOW_COUNT / WINDOW_MEDIAN

**Syntax:** `WINDOW_MIN(expr)`, `WINDOW_MAX(expr)`, `WINDOW_COUNT(expr)`, `WINDOW_MEDIAN(expr)`

**Semantics:** Min/Max/Count/Median of an aggregate over a window.

**LookML Equivalent:** None.

**Migration Risk:** UNSUPPORTED

---

## RANK / RANK_UNIQUE / RANK_DENSE / RANK_MODIFIED / RANK_PERCENTILE

**Syntax:** `RANK(SUM([Sales]))`, `RANK_UNIQUE(SUM([Sales]))`

**Semantics:** Rank of the current row's value within the current partition.

**SQL Equivalent (approximate):** `RANK() OVER (ORDER BY sales DESC)` — but only if the partition is known.

**LookML Equivalent:** None natively. Can be approximated in a PDT with `RANK() OVER (...)` if the ordering is fixed.

**Migration Risk:** UNSUPPORTED (may be HIGH-RISK approximation if partition is known)

**Notes:** If the ranking is over a fixed, well-defined partition (e.g., rank customers by total spend), this can be recreated in a derived table.

---

## INDEX

**Syntax:** `INDEX()`

**Semantics:** Returns the position (1-based index) of the current row within the current partition.

**LookML Equivalent:** None.

**Migration Risk:** UNSUPPORTED

---

## FIRST / LAST

**Syntax:** `FIRST()`, `LAST()`

**Semantics:** Returns the offset from the first/last row in the current partition.

**LookML Equivalent:** None.

**Migration Risk:** UNSUPPORTED

---

## LOOKUP

**Syntax:** `LOOKUP(expression, [offset])`

**Semantics:** Returns the value of an expression in a row that is `offset` positions from the current row.

**SQL Equivalent:** Approximately `LAG(field, 1)` or `LEAD(field, 1)` — but only if ordering is fixed.

**LookML Equivalent:** None natively. Can be approximated in a PDT with `LAG()` / `LEAD()` if the ordering is fixed.

**Migration Risk:** UNSUPPORTED (may be HIGH-RISK approximation)

---

## PREVIOUS_VALUE

**Syntax:** `PREVIOUS_VALUE(initial_value)`

**Semantics:** Returns the result of this table calculation in the previous row, or `initial_value` for the first row.

**LookML Equivalent:** None.

**Migration Risk:** UNSUPPORTED

---

## SIZE

**Syntax:** `SIZE()`

**Semantics:** Returns the number of rows in the current partition.

**LookML Equivalent:** None.

**Migration Risk:** UNSUPPORTED

---

## SCRIPT_* Functions

**Syntax:** `SCRIPT_REAL(...)`, `SCRIPT_STR(...)`, `SCRIPT_INT(...)`, `SCRIPT_BOOL(...)`

**Semantics:** Passes expressions to an external analytics extension (R, Python).

**LookML Equivalent:** None.

**Migration Risk:** UNSUPPORTED

---

## Migration Guidance for All Table Calculations

When encountering table calculations:

1. **Document the business intent** — what question is the user trying to answer?
2. **Identify if the partition is fixed** — if yes, a PDT with window functions may work.
3. **Flag as UNSUPPORTED** — do not include in LookML output.
4. **Add to migration notes** — describe what the calculation was doing and why it cannot be migrated automatically.
