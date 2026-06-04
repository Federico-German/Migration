# LookML Naming Conventions

## Overview

LookML has established naming conventions that improve readability, discoverability, and maintainability. Following these when migrating from Tableau ensures a professional, consistent output.

---

## View Naming

### Rules
- Use **snake_case** (lowercase with underscores).
- Name views after the **underlying concept**, not the table name when possible.
- Avoid database prefixes (e.g., use `orders` not `db_prod_orders`).
- Plural for tables containing multiple rows of a concept (e.g., `orders`, `customers`).
- Singular for lookup/dimension tables if preferred (both conventions are used).

### Examples

| Tableau Datasource Name | Recommended LookML View Name |
|---|---|
| "Orders" | `orders` |
| "Customer Data" | `customers` |
| "Prod_Orders_2024" | `orders` |
| "Sales_Fact" | `sales` or `orders` |
| "Dim_Geography" | `geography` or `regions` |
| "Orders (Superstore)" | `superstore_orders` |

### Derived Table Views
Name after the concept they represent, not the SQL:
- `customer_lifetime_value` not `clv_query`
- `ranked_products` not `product_rank_dt`

---

## Field Naming

### Dimensions

- Use **snake_case**.
- Omit the view name prefix (LookML qualifies automatically).
- Name after the **attribute**, not the column name.
- Boolean dimensions: prefix with `is_`, `has_`, or `can_`.

```lookml
dimension: customer_tier { ... }      # Good
dimension: cust_tier_cd { ... }       # Avoid (cryptic)
dimension: customers_customer_tier {} # Avoid (redundant prefix)
dimension: is_returning_customer { type: yesno ... } # Good boolean
```

### Measures

- Name after the **business concept** being measured.
- Include the aggregation type in the name when it adds clarity.
- Avoid generic names like `count` or `sum`.

```lookml
measure: order_count { type: count ... }          # Good
measure: total_revenue { type: sum ... }          # Good
measure: average_order_value { type: average ... } # Good
measure: unique_customers { type: count_distinct ... } # Good
measure: count { ... }  # Avoid (too generic)
```

### Dimension Groups

- Name after the **event or attribute**, not the time component.
- The dimension group name becomes a prefix for all generated dimensions.

```lookml
dimension_group: order { ... }    # Generates order_date, order_month, etc.
dimension_group: created { ... }  # Generates created_date, created_month, etc.
dimension_group: first_purchase { ... }  # Good: descriptive
dimension_group: date { ... }  # Avoid: too generic
```

---

## Label Conventions

### View Labels
```lookml
view: orders {
  label: "Orders"   # Simple, user-facing
}

view: customer_lifetime_value {
  label: "Customer Lifetime Value"  # Human-readable, Title Case
}
```

### Field Labels
- Use **Title Case** for labels.
- Labels should be self-explanatory to a business user.
- Include units when relevant (e.g., "Revenue (USD)", "Response Time (ms)").

```lookml
dimension: order_amount {
  label: "Order Amount"
  value_format_name: usd
}

measure: avg_response_time_ms {
  label: "Avg Response Time (ms)"
}
```

### When to Set Labels vs. Relying on Auto-Label
LookML auto-generates labels from field names (snake_case → Title Case). Only set explicit labels when:
- The auto-generated label is unclear or incorrect.
- The label needs to be different from the field name.
- You need to add units or context.

---

## File Naming

- One view per file: `orders.view.lkml`
- One explore per file (or group related explores): `orders.explore.lkml`
- Model file: `model_name.model.lkml`
- Derived tables: `customer_summary.view.lkml` (same convention as regular views)

---

## Group Labels

Use `group_label` to organize related fields in the UI:

```lookml
dimension: shipping_address_line1 {
  group_label: "Shipping Address"
  label: "Address Line 1"
  ...
}

dimension: shipping_city {
  group_label: "Shipping Address"
  label: "City"
  ...
}
```

---

## Migration Naming Guidance

When migrating from Tableau:

| Tableau Field Name | Recommended LookML Name |
|---|---|
| "Sales" | `total_revenue` (measure) or `revenue` (dimension) |
| "Profit Ratio" | `profit_margin` |
| "# Orders" | `order_count` |
| "Order Date" | `order` (dimension_group, generates `order_date`, etc.) |
| "Calculated Field 1" | Derive from business purpose |
| "Customer Name" | `customer_name` |
| "Sub-Category" | `subcategory` or `sub_category` |
| "Profit (Bin)" | `profit_tier` (type: tier) |

**Key principle:** Use the business name, not the technical/column name. The goal is for a business user to understand every field without documentation.
