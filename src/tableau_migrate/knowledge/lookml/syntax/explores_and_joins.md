# LookML Explores and Joins

## Overview

An `explore` in LookML is a starting point for querying data. It defines which views are available for a query and how they relate to each other via joins. Explores are the key to modeling Tableau's multi-datasource and relationship features.

---

## Basic Explore Syntax

```lookml
explore: orders {
  label: "Orders"
  description: "Order-level analysis including customers and products."

  join: customers {
    type: left_outer
    sql_on: ${orders.customer_id} = ${customers.id} ;;
    relationship: many_to_one
  }

  join: products {
    type: left_outer
    sql_on: ${orders.product_id} = ${products.id} ;;
    relationship: many_to_one
  }
}
```

---

## Explore Parameters

| Parameter | Description |
|---|---|
| `label` | Human-readable name in UI |
| `description` | Tooltip description |
| `hidden` | Hide from explore menu |
| `tags` | Tags for discoverability |
| `view_label` | Override the label for the base view in this explore |
| `sql_always_where` | Always-applied SQL WHERE filter (for row-level security) |
| `sql_always_having` | Always-applied SQL HAVING filter |
| `always_filter` | Required filters that users must set |
| `conditionally_filter` | Filters applied unless user sets specific filters |
| `access_filter` | Row-level access control |
| `aggregate_table` | Aggregate awareness configuration |
| `from` | Use a view but give it a different name in the explore |
| `view_name` | The view to use as the base of the explore |
| `cancel_grouping_fields` | Fields that disable GROUP BY when included |
| `persist_for` | Cache query results for this duration |
| `case_sensitive` | Case-sensitivity for string filters |

---

## Join Syntax

```lookml
join: view_name {
  type: left_outer
  sql_on: ${base_view.foreign_key} = ${view_name.primary_key} ;;
  relationship: many_to_one
  view_label: "Customer Info"
  fields: [id, name, tier]
}
```

### Join Parameters

| Parameter | Description |
|---|---|
| `type` | Join type (see below) |
| `sql_on` | Join condition SQL |
| `relationship` | Cardinality relationship (see below) |
| `view_label` | Override label for this joined view |
| `fields` | Limit which fields from the joined view are available |
| `from` | Use a different view definition but give it this join name |
| `required_joins` | Other joins that must be included when this join is used |
| `foreign_key` | Shorthand for `sql_on: ${base.foreign_key} = ${view.primary_key}` |

---

## Join Types

| Type | SQL Equivalent | Use When |
|---|---|---|
| `left_outer` | LEFT OUTER JOIN | Most common. Include all rows from base, match from right if exists. |
| `inner` | INNER JOIN | Only rows with matches in both tables. |
| `full_outer` | FULL OUTER JOIN | All rows from both tables. |
| `cross` | CROSS JOIN | Cartesian product. Rare. |

---

## Relationship Types

**Critical:** The `relationship` parameter tells LookML how to handle aggregation fanout. Getting this wrong causes incorrect counts and sums.

| Relationship | Description | When to Use |
|---|---|---|
| `many_to_one` | Many rows in base, one matching row in joined view | Most dimension lookups (orders → customers) |
| `one_to_many` | One row in base, many in joined view | Joining to a child table (customer → orders) |
| `one_to_one` | One row in each table per match | Same grain lookups |
| `many_to_many` | Many rows in both tables | Requires a bridge table; use carefully |

**Key rule:** `many_to_one` joins are safe (no fanout). `one_to_many` joins cause fanout — measures from the base table will be inflated unless properly handled. LookML uses `COUNT(DISTINCT primary_key)` automatically to handle fanout for count measures.

---

## Fanout Handling

When joining one-to-many:
```lookml
explore: customers {
  join: orders {
    type: left_outer
    sql_on: ${customers.id} = ${orders.customer_id} ;;
    relationship: one_to_many
  }
}
```

LookML automatically uses `COUNT(DISTINCT ${customers.id})` for `type: count` measures on the customers view to handle the fanout. For `type: sum` on customer-level fields, use `type: sum` with `sql` on the customers view — LookML will deduplicate using symmetric aggregates if the database supports it.

---

## Using `from` for Multiple Joins to the Same View

```lookml
explore: orders {
  join: shipping_address {
    from: addresses
    type: left_outer
    sql_on: ${orders.shipping_address_id} = ${shipping_address.id} ;;
    relationship: many_to_one
  }

  join: billing_address {
    from: addresses
    type: left_outer
    sql_on: ${orders.billing_address_id} = ${billing_address.id} ;;
    relationship: many_to_one
  }
}
```

---

## `always_filter` and `conditionally_filter`

```lookml
explore: orders {
  always_filter: {
    filters: [orders.status: "complete,returned"]
  }

  conditionally_filter: {
    filters: [orders.created_date: "90 days"]
    unless: [orders.id]
  }
}
```

---

## Migration from Tableau Notes

### Tableau Datasource → LookML Explore

Each Tableau primary datasource typically becomes one LookML explore. Related datasources (via join) become joined views.

### Tableau Data Blending → LookML Joins

Tableau data blending (linking fields from two data sources):
```
Tableau primary: orders datasource → LookML base view
Tableau secondary (blended): customers datasource → LookML joined view
Blend field: customer_id
```

LookML:
```lookml
explore: orders {
  join: customers {
    type: left_outer
    sql_on: ${orders.customer_id} = ${customers.id} ;;
    relationship: many_to_one
  }
}
```

### Relationship Inference Rules

- If datasource A has a field called `customer_id` and datasource B has a field called `id` or `customer_id` on a customer grain → `many_to_one` join.
- If joining a fact table to a dimension table → `many_to_one`.
- If joining parent to child records → `one_to_many`.
- When in doubt → `many_to_one` is safer (no fanout risk).
