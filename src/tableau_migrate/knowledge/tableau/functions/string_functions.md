# Tableau String Functions

## Overview

String functions manipulate text values. Most map directly to SQL string functions and have LookML `type: string` dimension equivalents.

---

## LEFT

**Syntax:** `LEFT(string, num_chars)`

**Semantics:** Returns the first `num_chars` characters from `string`.

**SQL Equivalent:** `LEFT(field, n)` (most databases) or `SUBSTRING(field, 1, n)`

**LookML Mapping:**
```lookml
dimension: short_code {
  type: string
  sql: LEFT(${TABLE}.product_code, 3) ;;
}
```

---

## RIGHT

**Syntax:** `RIGHT(string, num_chars)`

**Semantics:** Returns the last `num_chars` characters from `string`.

**SQL Equivalent:** `RIGHT(field, n)`

**LookML Mapping:**
```lookml
dimension: suffix {
  type: string
  sql: RIGHT(${TABLE}.code, 2) ;;
}
```

---

## MID

**Syntax:** `MID(string, start, [length])`

**Semantics:** Returns a substring starting at `start` (1-indexed), optionally limited to `length` characters.

**SQL Equivalent:** `SUBSTRING(field, start, length)` or `SUBSTR(field, start, length)`

**LookML Mapping:**
```lookml
dimension: middle_segment {
  type: string
  sql: SUBSTRING(${TABLE}.code, 3, 4) ;;
}
```

**Migration Notes:** Start index is 1-based in Tableau. SQL SUBSTRING is also 1-based in most databases, but verify for the target DB.

---

## CONTAINS

**Syntax:** `CONTAINS(string, substring)`

**Semantics:** Returns TRUE if `string` contains `substring`.

**SQL Equivalent:** `field LIKE '%substring%'` or `POSITION(substring IN field) > 0`

**LookML Mapping:**
```lookml
dimension: has_promo {
  type: yesno
  sql: ${TABLE}.description LIKE '%promo%' ;;
}
```

**Migration Notes:** CONTAINS is often used in calculated dimensions that should become `type: yesno` in LookML.

---

## REPLACE

**Syntax:** `REPLACE(string, old_substring, new_substring)`

**Semantics:** Replaces all occurrences of `old_substring` with `new_substring`.

**SQL Equivalent:** `REPLACE(field, old, new)`

**LookML Mapping:**
```lookml
dimension: cleaned_name {
  type: string
  sql: REPLACE(${TABLE}.name, '_', ' ') ;;
}
```

---

## UPPER / LOWER

**Syntax:** `UPPER(string)`, `LOWER(string)`

**Semantics:** Converts string to all uppercase / all lowercase.

**SQL Equivalent:** `UPPER(field)`, `LOWER(field)`

**LookML Mapping:**
```lookml
dimension: normalized_status {
  type: string
  sql: LOWER(${TABLE}.status) ;;
}
```

---

## TRIM / LTRIM / RTRIM

**Syntax:** `TRIM(string)`, `LTRIM(string)`, `RTRIM(string)`

**Semantics:** Removes leading and/or trailing whitespace.

**SQL Equivalent:** `TRIM(field)`, `LTRIM(field)`, `RTRIM(field)`

**LookML Mapping:**
```lookml
dimension: clean_name {
  type: string
  sql: TRIM(${TABLE}.customer_name) ;;
}
```

---

## LEN

**Syntax:** `LEN(string)`

**Semantics:** Returns the number of characters in a string.

**SQL Equivalent:** `LENGTH(field)` or `LEN(field)` (SQL Server)

**LookML Mapping:**
```lookml
dimension: description_length {
  type: number
  sql: LENGTH(${TABLE}.description) ;;
}
```

---

## SPLIT

**Syntax:** `SPLIT(string, delimiter, token_number)`

**Semantics:** Splits `string` by `delimiter` and returns the Nth token (1-indexed, or negative for from the end).

**SQL Equivalent:** Database-dependent. In BigQuery: `SPLIT(field, delim)[ORDINAL(n)]`. In Postgres: `SPLIT_PART(field, delim, n)`.

**LookML Mapping:**
```lookml
dimension: domain {
  type: string
  sql: SPLIT_PART(${TABLE}.email, '@', 2) ;;
}
```

**Migration Notes:** SPLIT varies significantly across databases. Verify the target DB syntax.

---

## REGEXP_MATCH / REGEXP_EXTRACT / REGEXP_REPLACE

**Syntax:** `REGEXP_MATCH(string, pattern)`, `REGEXP_EXTRACT(string, pattern)`, `REGEXP_REPLACE(string, pattern, replacement)`

**Semantics:** Regular expression operations.

**SQL Equivalent:** Database-dependent. Most modern databases support `REGEXP_LIKE`, `REGEXP_EXTRACT`, `REGEXP_REPLACE`.

**LookML Mapping:**
```lookml
dimension: extracted_code {
  type: string
  sql: REGEXP_EXTRACT(${TABLE}.description, r'[A-Z]{3}-[0-9]+') ;;
}
```

**Migration Notes:** Regex syntax varies between Tableau and target databases. Test carefully.

---

## ASCII / CHAR

**Syntax:** `ASCII(string)`, `CHAR(number)`

**Semantics:** Returns ASCII code of first character / character from ASCII code.

**SQL Equivalent:** `ASCII(field)`, `CHR(n)` or `CHAR(n)`

**Migration Notes:** Rarely used in calculated fields. Direct SQL mapping.

---

## Migration Summary Table

| Tableau Function | SQL Equivalent | LookML Type |
|---|---|---|
| LEFT | LEFT / SUBSTRING | string |
| RIGHT | RIGHT / SUBSTRING | string |
| MID | SUBSTRING / SUBSTR | string |
| CONTAINS | LIKE / POSITION | yesno |
| REPLACE | REPLACE | string |
| UPPER / LOWER | UPPER / LOWER | string |
| TRIM / LTRIM / RTRIM | TRIM / LTRIM / RTRIM | string |
| LEN | LENGTH / LEN | number |
| SPLIT | SPLIT_PART (varies) | string |
| REGEXP_* | Database-dependent | string / yesno |
