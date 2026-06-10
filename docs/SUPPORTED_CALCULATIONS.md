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

### Simple Aggregations
```
SUM([Sales])
AVG([Profit Margin])
COUNTD([Customer ID])
MIN([Order Date])
MAX([Discount])
COUNT([Order ID])
```
Translates to:
```sql
SUM(sales)
AVG(profit_margin)
COUNT(DISTINCT customer_id)
MIN(order_date)
MAX(discount)
COUNT(order_id)
```
`COUNTD` maps to `COUNT(DISTINCT ...)`. All six functions are matched as standalone expressions only.

### String Functions

#### UPPER / LOWER / TRIM / LEN
```
UPPER([Customer Name])
LOWER([Category])
TRIM([Product Name])
LEN([Description])
```
Translates to:
```sql
UPPER(customer_name)
LOWER(category)
TRIM(product_name)
LENGTH(description)
```
`LEN` maps to `LENGTH` (standard SQL).

#### REPLACE
```
REPLACE([Status], "Pending", "In Progress")
```
Translates to:
```sql
REPLACE(status, 'Pending', 'In Progress')
```
Double-quoted string literals are converted to single-quoted SQL literals.

### Date Constants and Functions

#### TODAY / NOW
```
TODAY()
NOW()
```
Translates to:
```sql
CURRENT_DATE()
CURRENT_TIMESTAMP()
```

#### DATEPART
```
DATEPART('year', [Order Date])
DATEPART('month', [Ship Date])
```
Translates to:
```sql
EXTRACT(YEAR FROM order_date)
EXTRACT(MONTH FROM ship_date)
```
Supported part names: `year`, `quarter`, `month`, `day`, `week`, `hour`, `minute`, `second`.
Unknown parts (e.g. `iso_week`) produce `needs_human_review`.

### Null-Handling Functions

#### ZN
```
ZN([Discount])
```
Translates to:
```sql
COALESCE(discount, 0)
```

#### ISNULL
```
ISNULL([Ship Date])
```
Translates to:
```sql
ship_date IS NULL
```

#### IFNULL
```
IFNULL([Preferred Name], "Unknown")
IFNULL([Discount], 0)
IFNULL([Preferred Name], [Legal Name])
```
Translates to:
```sql
COALESCE(preferred_name, 'Unknown')
COALESCE(discount, 0)
COALESCE(preferred_name, legal_name)
```
The replacement argument may be a string literal, numeric literal, or field reference.

### Wrapped Null Safety — ZN(AGG([field]))
```
ZN(SUM([Sales]))
ZN(AVG([Profit]))
ZN(COUNTD([Customer ID]))
```
Translates to:
```sql
COALESCE(SUM(sales), 0)
COALESCE(AVG(profit), 0)
COALESCE(COUNT(DISTINCT customer_id), 0)
```
Composite pattern matched before both simple `ZN` and simple aggregation patterns.
Supported inner functions: `SUM`, `AVG`, `MIN`, `MAX`, `COUNT`, `COUNTD`.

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

LOD support depends on the variant and whether the LLM agent path is enabled:

| Variant | Deterministic path | LLM agent path (`--mode auto`) |
|---|---|---|
| `FIXED` | `needs_human_review` (no output) | **LLM-assisted** — generates a derived table view + explore join |
| `INCLUDE` | `needs_human_review` (no output) | **Best-effort LLM-assisted** — human review recommended |
| `EXCLUDE` | `needs_human_review` (no output) | **Best-effort LLM-assisted** — human review recommended |
| Nested LOD | `unsupported` (no output) | `unsupported` — not attempted |

**LLM agent path (FIXED LOD):** The analyze phase parses the LOD formula, creates
a new `ViewSchema` for a derived table (e.g. `orders_customer_total_sales`), adds
a `RelationshipSchema` for the explore join, and reclassifies the original field
as a dimension referencing the derived table. The generate phase emits the
`derived_table: { sql: ... ;; }` block and the explore join definition.

**INCLUDE/EXCLUDE LODs:** The LLM makes a best-effort translation. These variants
are view-granularity-dependent and the result should always be reviewed by a human
engineer. The `needs_human_review` flag remains set after LLM enrichment.

**Nested LODs** (`{FIXED [A] : AVG({FIXED [B] : SUM([C])})}`): Remain
`unsupported` in all modes. No LookML is emitted.

---

## LLM-Assisted Translation (opt-in)

For formula patterns not matched by the rules above, the tool can
optionally call OpenAI to suggest a SQL candidate. The suggestion is
**always validated** by the deterministic SQL validator before acceptance.
If the validator rejects the suggestion, the field is marked
`needs_human_review` and recorded in the audit log.

Set `OPENAI_API_KEY` and pass `--mode auto` to enable LLM-assisted
translation.
