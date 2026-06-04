# Common Migration Pitfalls

## Overview

These are the most frequent mistakes and complexity sources when migrating Tableau workbooks to LookML. Understanding them prevents incorrect migrations and helps identify where human review is needed.

---

## 1. Fanout (Incorrect Counts and Sums)

**What it is:** When joining a table to another with a one-to-many relationship, each row in the base table is duplicated once per matching row in the joined table. Aggregating a base-table column then inflates the result.

**Tableau behavior:** Tableau handles fanout through data blending (pre-aggregating secondary sources) and its join model. Users often don't realize their datasource has this protection.

**LookML risk:** If you join `customers` to `orders` (one customer → many orders) and then `SUM(customers.lifetime_value)`, you'll get each customer's value counted once per order — wrong.

**Solution:**
- Use `type: count_distinct` instead of `type: count` for base-table entities.
- Use `relationship: many_to_one` on joins where the base table has many rows per joined row.
- For `relationship: one_to_many`, LookML uses symmetric aggregates (if supported by the DB) or `COUNT(DISTINCT pk)` — but check.
- Consider modeling from the granular table (orders) as the base, not the aggregate (customers).

**Detection signal:** Count of customers that changes based on which order-level dimensions are added.

---

## 2. Aggregation Level Changes

**What it is:** In Tableau, you can have `SUM([Sales])` and the granularity adjusts automatically based on what's in the view. In LookML, measures are defined once and always aggregate the same column.

**Tableau behavior:**
- `SUM([Sales])` in a Customer-level view = total sales per customer.
- `SUM([Sales])` in a Product-level view = total sales per product.
- Same formula, different result based on view.

**LookML difference:**
- `measure: total_sales { type: sum; sql: ${TABLE}.sales }` always sums `sales` — the granularity is controlled by GROUP BY, which LookML generates based on which dimensions are in the query.
- The behavior is actually the same — but confusion arises when Tableau calculated fields mix row-level and aggregate calculations.

**Pitfall:** Row-level Tableau calculated fields (e.g., `[Price] * [Quantity]`) must become LookML dimensions or use `sql` in a measure to aggregate correctly.

**Wrong:** `measure: total_extended_price { type: sum; sql: ${price} * ${quantity} }` — if `price` and `quantity` are already measures (aggregates), this won't work.

**Right:** `measure: total_extended_price { type: sum; sql: ${TABLE}.price * ${TABLE}.quantity }` — use table columns in the sql.

---

## 3. LOD → Derived Table Complexity

**What it is:** Tableau FIXED LOD expressions look simple in the formula but require significant SQL infrastructure in LookML.

**Tableau:** `{ FIXED [Customer ID] : SUM([Sales]) }` — one line.

**LookML:** Requires:
1. A derived table with the aggregation at the customer grain.
2. A view definition for that derived table.
3. A join in the explore.
4. A field in the derived table view.

**Risk:** Chained LODs (LODs referencing LODs) require nested derived tables, which can cause performance and maintenance issues.

**Mitigation:** For each FIXED LOD, document the grain and verify the derived table joins correctly at the right level.

---

## 4. Table Calculation Impossibility

**What it is:** Tableau table calculations (RUNNING_SUM, RANK, WINDOW_SUM, etc.) run on the query result set in the browser/server. There is no SQL equivalent that can be generated at query time by LookML.

**Common user expectation:** "The running total of sales" should just work.

**Reality:** In LookML, this requires either:
- A derived table with a window function (works only if the sort order is fixed and known).
- `type: running_total` in LookML (Looker post-query, limited).

**Risk:** Users may not realize their "simple" Tableau calculation is a table calculation. Look for functions like `RUNNING_SUM`, `WINDOW_SUM`, `RANK`, `INDEX`, `FIRST`, `LAST`, `LOOKUP`, `PREVIOUS_VALUE`, `SIZE`.

**Action:** Flag all table calculations as UNSUPPORTED. Document the business intent so analysts can manually recreate them in Looker.

---

## 5. Parameter Migration Limitations

**What it is:** Tableau parameters allow users to control calculation logic interactively (switch between measures, change thresholds, toggle date granularities).

**LookML equivalent:** `parameter` fields with liquid templating (`{% parameter %}`).

**Complexity:**
- Simple threshold parameters (a number to compare against) → straightforward.
- Dynamic measure switching (`SUM([Sales])` vs `SUM([Profit])` based on parameter) → requires `parameter` + `dimension` or `measure` using liquid.
- Dynamic date granularity switching → requires liquid in `sql` of a dimension_group.

**Risk:** Parameter logic embedded in calculations is easy to miss during migration. Check for `[parameter_name]` references in formula strings.

---

## 6. Null Handling Differences

**Tableau defaults:**
- NULL strings display as blank, not "null".
- NULL in arithmetic makes the whole expression NULL (Tableau shows blank).
- `ZN([field])` treats NULL as 0 — very common pattern.

**LookML/SQL:**
- NULL in arithmetic propagates NULL in SQL (same behavior).
- `COALESCE(field, 0)` is the correct translation of `ZN`.
- String NULL and empty string ('') are different in SQL; Tableau sometimes treats them the same.

**Common mistakes:**
- Forgetting to add `COALESCE(..., 0)` when `ZN` was used in Tableau → broken sums.
- Division-by-zero when denominator is NULL or 0 → always use `NULLIF(denominator, 0)`.

---

## 7. String vs. Number Type Ambiguity

**What it is:** Tableau is looser about types than SQL. A column might be treated as a number in one calculation and a string in another.

**Examples:**
- Zip codes: Tableau treats them as strings (preserves leading zeros). SQL databases may store them as integers.
- Customer ID: May look like a number but should be treated as a string if it has leading zeros or alpha characters.

**Mitigation:** Check the source column type in the database, not Tableau's interpretation.

---

## 8. Multi-Datasource Workbooks

**What it is:** Workbooks with multiple primary datasources, not just data blending.

**Tableau behavior:** Each datasource has its own connection, fields, and calculated fields. Worksheets can use different datasources.

**LookML challenge:** LookML models are per-project. Connecting to multiple databases requires multiple connections in the Looker model.

**Risk:** MEDIUM to HIGH. Requires careful mapping of each datasource to a separate view and explore. Cross-datasource calculations are not possible without a derived table that JOINs across connections (only within the same database).

---

## 9. Calculated Fields Referencing Other Calculated Fields

**What it is:** Tableau allows nesting calculated fields (field A uses field B, which uses field C). This creates a dependency chain.

**LookML challenge:** LookML also supports referencing fields with `${field_name}`, but the dependency must be resolved at definition time (no circular references).

**Risk:** LOW to MEDIUM. Usually fine, but watch for:
- Circular dependencies (impossible in LookML).
- Aggregate fields referenced inside non-aggregate contexts.

---

## 10. Hidden Dimensions Used as Filters

**What it is:** Tableau workbooks often have hidden calculated fields used only as quick filters or context filters.

**LookML approach:** Model these as `hidden: yes` dimensions or use `access_filter` / `sql_always_where` for permanent filters.

**Risk:** LOW. Easy to handle, but easy to miss if the fields aren't visible in the workbook.
