# Tableau Logical Functions

## Overview

Logical functions implement conditional logic. They map to SQL CASE WHEN expressions and have direct LookML equivalents.

---

## IF / THEN / ELSE / ELSEIF

**Syntax:**
```
IF condition THEN value
[ELSEIF condition2 THEN value2]
...
[ELSE default_value]
END
```

**Semantics:** Evaluates conditions in order and returns the first matching value.

**SQL Equivalent:**
```sql
CASE
  WHEN condition THEN value
  WHEN condition2 THEN value2
  ELSE default_value
END
```

**LookML Mapping:**
```lookml
dimension: order_tier {
  type: string
  sql: CASE
    WHEN ${TABLE}.order_amount >= 10000 THEN 'Enterprise'
    WHEN ${TABLE}.order_amount >= 1000 THEN 'Mid-Market'
    ELSE 'SMB'
  END ;;
}
```

**Migration Notes:**
Multi-branch IF/ELSEIF maps cleanly to CASE WHEN. Identify whether the output is a string category (→ `type: string`), a number (→ `type: number`), or a boolean (→ `type: yesno`).

---

## CASE / WHEN / ELSE

**Syntax:**
```
CASE expression
WHEN value1 THEN result1
WHEN value2 THEN result2
ELSE default_result
END
```

**Semantics:** Matches `expression` against specific values. Similar to a switch statement.

**SQL Equivalent:**
```sql
CASE expression
  WHEN value1 THEN result1
  WHEN value2 THEN result2
  ELSE default_result
END
```

**LookML Mapping:**
```lookml
dimension: region_label {
  type: string
  sql: CASE ${TABLE}.region_code
    WHEN 'NA' THEN 'North America'
    WHEN 'EU' THEN 'Europe'
    ELSE 'Other'
  END ;;
}
```

**Migration Notes:**
Direct mapping to SQL CASE expression. Same as IF but using equality matching.

---

## IIF

**Syntax:** `IIF(condition, true_value, false_value, [null_value])`

**Semantics:** Ternary IF. If condition is TRUE, return `true_value`; if FALSE, return `false_value`; if NULL, return `null_value` (defaults to NULL if not specified).

**SQL Equivalent:**
```sql
CASE WHEN condition THEN true_value
     WHEN condition IS NULL THEN null_value
     ELSE false_value
END
```
Or for simple cases: `IF(condition, true_value, false_value)` (MySQL, BigQuery)

**LookML Mapping:**
```lookml
dimension: is_returned {
  type: yesno
  sql: ${TABLE}.return_date IS NOT NULL ;;
}
```

**Migration Notes:**
IIF is often used for boolean flags → model as `type: yesno`. For non-boolean results, use CASE WHEN. The optional `null_value` parameter should be handled explicitly in SQL with `CASE WHEN ... IS NULL`.

---

## ZN

**Syntax:** `ZN(expression)`

**Semantics:** Returns `expression` if it is not NULL; returns 0 (zero) if it is NULL. Equivalent to `IFNULL(expression, 0)`.

**SQL Equivalent:** `COALESCE(expression, 0)` or `IFNULL(expression, 0)` (MySQL) or `NVL(expression, 0)` (Oracle)

**LookML Mapping:**
```lookml
dimension: safe_quantity {
  type: number
  sql: COALESCE(${TABLE}.quantity, 0) ;;
}
```

**Migration Notes:**
Very common in Tableau. Always maps to `COALESCE(field, 0)` in SQL. Used to prevent NULL propagation in arithmetic.

---

## IFNULL

**Syntax:** `IFNULL(expression, replacement_value)`

**Semantics:** Returns `expression` if not NULL, otherwise returns `replacement_value`.

**SQL Equivalent:** `COALESCE(expression, replacement_value)` or `IFNULL(expression, replacement)` (MySQL)

**LookML Mapping:**
```lookml
dimension: fallback_name {
  type: string
  sql: COALESCE(${TABLE}.preferred_name, ${TABLE}.legal_name) ;;
}
```

**Migration Notes:**
Use `COALESCE` for maximum database compatibility.

---

## ISNULL

**Syntax:** `ISNULL(expression)`

**Semantics:** Returns TRUE if `expression` is NULL, FALSE otherwise.

**SQL Equivalent:** `expression IS NULL`

**LookML Mapping:**
```lookml
dimension: has_no_ship_date {
  type: yesno
  sql: ${TABLE}.ship_date IS NULL ;;
}
```

**Migration Notes:**
Boolean output → use `type: yesno`. The negation `NOT ISNULL(x)` maps to `x IS NOT NULL`.

---

## AND / OR / NOT

**Syntax:** `condition1 AND condition2`, `condition1 OR condition2`, `NOT condition`

**Semantics:** Standard boolean operators.

**SQL Equivalent:** `AND`, `OR`, `NOT`

**LookML Mapping:**
Used directly in SQL expressions within dimension/measure `sql` parameters.

---

## IN / NOT IN

**Syntax:** `expression IN (value1, value2, ...)`

**Semantics:** Returns TRUE if expression matches any value in the list.

**SQL Equivalent:** `expression IN (value1, value2, ...)`

**LookML Mapping:**
```lookml
dimension: is_key_region {
  type: yesno
  sql: ${TABLE}.region IN ('US', 'UK', 'DE') ;;
}
```

---

## Migration Summary Table

| Tableau Function | SQL Equivalent | LookML Type Hint |
|---|---|---|
| IF/THEN/ELSE | CASE WHEN | string / number / yesno |
| CASE/WHEN | CASE expression | string / number |
| IIF | CASE WHEN or IF() | yesno / string |
| ZN | COALESCE(expr, 0) | number |
| IFNULL | COALESCE | string / number |
| ISNULL | IS NULL | yesno |
| AND / OR / NOT | AND / OR / NOT | (used in conditions) |
| IN | IN (...) | yesno |
