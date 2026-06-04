# Supported Calculation Patterns

This document lists every Tableau calculated-field formula pattern that
`tableau-migrate` can translate deterministically to LookML SQL, plus the
patterns that are **not** supported and must be handled manually.

---

## Supported Patterns

### Aggregate Ratio
```
SUM([Numerator]) / SUM([Denominator])
```
Translates to:
```sql
SUM(numerator) / NULLIF(SUM(denominator), 0)
```

### Simple IF / THEN / ELSE
```
IF [Status] = "Active" THEN 1 ELSE 0 END
```
Translates to:
```sql
CASE WHEN status = 'Active' THEN 1 ELSE 0 END
```

### String Concatenation
```
[First Name] + " " + [Last Name]
```
Translates to:
```sql
CONCAT(first_name, ' ', last_name)
```

### Row-level Arithmetic
```
[Revenue] - [Cost]
[Price] * [Quantity]
```
Translates to:
```sql
revenue - cost
price * quantity
```

### IIF Expression
```
IIF([Sales] > 0, "Yes", "No")
IIF([Status] = "Active", 1, 0, -1)
```
Translates to:
```sql
CASE WHEN sales > 0 THEN 'Yes' ELSE 'No' END
CASE WHEN status IS NULL THEN -1 WHEN status = 'Active' THEN 1 ELSE 0 END
```
The optional 4th argument (`null_value`) generates a leading `IS NULL` guard branch.

### CASE / WHEN Expression
```
CASE [Region] WHEN "East" THEN 1 WHEN "West" THEN 2 ELSE 0 END
CASE [Status] WHEN "Active" THEN 1 WHEN "Inactive" THEN 0 END
```
Translates to:
```sql
CASE region WHEN 'East' THEN 1 WHEN 'West' THEN 2 ELSE 0 END
CASE status WHEN 'Active' THEN 1 WHEN 'Inactive' THEN 0 END
```
ELSE clause is optional.

### DATEADD
```
DATEADD('month', 1, [Order Date])
```
Translates to:
```sql
DATEADD('month', 1, order_date)
```

### DATEDIFF
```
DATEDIFF('day', [Order Date], [Ship Date])
```
Translates to:
```sql
DATEDIFF('day', order_date, ship_date)
```

### CONTAINS
```
CONTAINS([Customer Name], "Corp")
```
Translates to:
```sql
customer_name LIKE '%Corp%'
```

### LEFT / RIGHT
```
LEFT([Product Code], 3)
RIGHT([SKU], 4)
```
Translates to:
```sql
LEFT(product_code, 3)
RIGHT(sku, 4)
```

### ROUND
```
ROUND([Discount], 2)
```
Translates to:
```sql
ROUND(discount, 2)
```

---

## Unsupported Patterns (documented, not migrated)

The following patterns are detected and recorded in
`reports/unsupported_features.md`. They are **never** emitted as LookML.

### Table Calculations

All Tableau table calculation functions are unsupported:

| Function | Example |
|---|---|
| `WINDOW_SUM` | `WINDOW_SUM(SUM([Sales]))` |
| `RUNNING_TOTAL` | `RUNNING_SUM(SUM([Sales]))` |
| `RANK` | `RANK(SUM([Sales]))` |
| `RANK_DENSE` | `RANK_DENSE(SUM([Sales]))` |
| `INDEX` | `INDEX()` |
| `FIRST` | `FIRST()` |
| `LAST` | `LAST()` |
| `LOOKUP` | `LOOKUP(SUM([Sales]), -1)` |
| `SIZE` | `SIZE()` |

**Reason:** Table calculations operate over a result set partition, not
over raw rows. LookML has no equivalent construct.

### LOD (Level of Detail) Expressions

All LOD variants are unsupported:

| Variant | Example |
|---|---|
| `FIXED` | `{FIXED [Region] : SUM([Sales])}` |
| `INCLUDE` | `{INCLUDE [Customer] : SUM([Profit])}` |
| `EXCLUDE` | `{EXCLUDE [Category] : AVG([Discount])}` |

**Reason:** LOD expressions require query rewriting that cannot be safely
automated. The equivalent in LookML typically requires a separate derived
table or a `measure_filter` — a design decision that must be made by a
human engineer.

---

## LLM-Assisted Translation (opt-in)

For formula patterns not matched by the rules above, the tool can
optionally call OpenAI to suggest a SQL candidate. The suggestion is
**always validated** by the deterministic SQL validator before acceptance.
If the validator rejects the suggestion, the field is marked
`needs_human_review` and recorded in the audit log.

Set `OPENAI_API_KEY` and pass `--mode auto` to enable LLM-assisted
translation.
