# LookML Dimensions

## Overview

A `dimension` in LookML is a non-aggregate field that maps to a column or SQL expression. Dimensions become filters, row labels, and grouping axes in Looker explores.

---

## Basic Syntax

```lookml
dimension: field_name {
  type: string
  sql: ${TABLE}.column_name ;;
  label: "Human-Readable Label"
  description: "What this field represents."
}
```

---

## Required Parameters

| Parameter | Description |
|---|---|
| `type` | Data type of the dimension (see types below) |
| `sql` | SQL expression for the field. Use `${TABLE}.column` to reference the current view's table. |

---

## Common Optional Parameters

| Parameter | Description | Example |
|---|---|---|
| `label` | Human-readable name shown in Looker UI | `label: "Order Date"` |
| `description` | Tooltip text shown in Looker UI | `description: "The date the order was placed."` |
| `hidden` | If `yes`, hides from UI but keeps available in SQL | `hidden: yes` |
| `primary_key` | If `yes`, marks as the view's primary key | `primary_key: yes` |
| `tags` | String tags for categorization/search | `tags: ["finance", "kpi"]` |
| `value_format` | Format string for display | `value_format: "$#,##0.00"` |
| `value_format_name` | Named format reference | `value_format_name: usd` |
| `drill_fields` | Fields to show when user clicks for detail | `drill_fields: [id, name, date]` |
| `link` | URL action when user clicks the value | |
| `case` | SQL CASE expression shorthand | |
| `map_layer_name` | Geographic map layer | |
| `alias` | Alternative field names for backwards compatibility | |
| `group_label` | Groups field under a sub-header in the UI | `group_label: "Order Info"` |
| `group_item_label` | Label within the group | |

---

## Dimension Types

### `type: string`
Text fields. Default type.
```lookml
dimension: status {
  type: string
  sql: ${TABLE}.order_status ;;
}
```

### `type: number`
Numeric fields (integer or decimal). Use for IDs, quantities, calculated numbers.
```lookml
dimension: order_amount {
  type: number
  sql: ${TABLE}.order_amount ;;
  value_format_name: usd
}
```

### `type: yesno`
Boolean fields. Renders as "Yes"/"No" in UI. SQL expression should evaluate to TRUE/FALSE or 1/0.
```lookml
dimension: is_returned {
  type: yesno
  sql: ${TABLE}.return_date IS NOT NULL ;;
}
```

### `type: date`
Date fields (no time). Rarely used alone — prefer `dimension_group`.
```lookml
dimension: birth_date {
  type: date
  sql: ${TABLE}.birth_date ;;
}
```

### `type: time`
Datetime fields (no time). Rarely used alone — prefer `dimension_group`.

### `type: tier`
Bucketed numeric ranges. Equivalent to Tableau bins.
```lookml
dimension: order_size_tier {
  type: tier
  tiers: [0, 100, 500, 1000, 5000]
  sql: ${TABLE}.order_amount ;;
  style: integer
}
```
`style` options: `integer` (0-100), `relational` (≥0 and <100), `classic` (0 to 100).

### `type: zipcode`
ZIP/postal codes — enables map visualization in Looker.
```lookml
dimension: postal_code {
  type: zipcode
  sql: ${TABLE}.zip_code ;;
}
```

### `type: distance`
Geographic distance between two points.

### `type: duration`
Duration between two timestamps (use `dimension_group` instead).

### `type: location`
Geographic coordinates (lat/lon pair).

---

## Referencing Other Fields

Use `${field_name}` to reference another dimension in the same view:
```lookml
dimension: full_name {
  type: string
  sql: CONCAT(${first_name}, ' ', ${last_name}) ;;
}
```

Use `${view_name.field_name}` to reference a field in another view:
```lookml
dimension: customer_tier {
  type: string
  sql: ${customers.tier} ;;
}
```

---

## Case Shorthand

```lookml
dimension: order_category {
  type: string
  case: {
    when: {
      sql: ${order_amount} >= 10000 ;;
      label: "Enterprise"
    }
    when: {
      sql: ${order_amount} >= 1000 ;;
      label: "Mid-Market"
    }
    else: "SMB"
  }
}
```

---

## Primary Key Best Practices

Every view should have exactly one primary key dimension:
```lookml
dimension: id {
  type: number
  primary_key: yes
  hidden: yes
  sql: ${TABLE}.id ;;
}
```

Mark as `hidden: yes` if users don't need to see the raw ID. The primary key is used by Looker for `type: count` measures automatically.

---

## Migration from Tableau Notes

- Tableau **dimensions** → LookML `dimension` (most cases).
- Tableau **calculated dimensions** → LookML `dimension` with SQL expression.
- Tableau **boolean calculated fields** → `type: yesno`.
- Tableau **date dimensions** → use `dimension_group` (see dimension_groups.md).
- Tableau **bins** → `type: tier`.
- Tableau **geographic fields** → `type: zipcode` or `type: location`.
