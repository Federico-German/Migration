# LookML Dashboard Syntax

LookML dashboards (`.dashboard.lookml` files) define dashboards as code, enabling version control and programmatic management.

---

## Basic Dashboard Structure

```lookml
- dashboard: sales_overview
  title: Sales Overview
  layout: newspaper          # newspaper (default), tile, static
  preferred_viewer: dashboards-next
  description: "Key sales metrics for leadership"
  refresh: 1 hour           # Auto-refresh interval

  # Dashboard-level filters
  filters:
  - name: date_filter
    title: Date Range
    type: date_filter
    default_value: "90 days"
    allow_multiple_values: false
    required: false
    explore: orders
    field: orders.created_date

  - name: region_filter
    title: Region
    type: field_filter
    default_value: ''
    explore: orders
    field: users.region
    listens_to_filters: []

  # Dashboard elements (tiles)
  elements:
  - title: Total Revenue
    name: total_revenue_tile
    model: my_model
    explore: orders
    type: single_value
    fields: [orders.total_revenue]
    filters:
      orders.status: "complete"
    limit: 500
    listen:
      date_filter: orders.created_date
      region_filter: users.region
    row: 0
    col: 0
    width: 4
    height: 2

  - title: Revenue Over Time
    name: revenue_over_time
    model: my_model
    explore: orders
    type: looker_line
    fields: [orders.created_month, orders.total_revenue]
    sorts: [orders.created_month asc]
    limit: 500
    listen:
      date_filter: orders.created_date
    row: 0
    col: 4
    width: 16
    height: 6

  - title: Orders by Status
    name: orders_by_status
    model: my_model
    explore: orders
    type: looker_pie
    fields: [orders.status, orders.count]
    sorts: [orders.count desc]
    limit: 500
    row: 6
    col: 0
    width: 8
    height: 6
```

---

## Dashboard Layout Parameters

**Top-level dashboard parameters:**

| Parameter | Description |
|-----------|-------------|
| `dashboard` | Unique identifier (slug) for the dashboard |
| `title` | Display title |
| `layout` | `newspaper` (auto-flow), `tile` (grid), `static` (pixel-precise) |
| `preferred_viewer` | `dashboards-next` for new Looker dashboards |
| `description` | Dashboard description |
| `refresh` | Auto-refresh interval (e.g., `1 hour`, `5 minutes`) |
| `filters` | Dashboard-level filter controls |
| `elements` | Dashboard tiles (charts, text, buttons) |

---

## Filter Parameters

```lookml
filters:
- name: date_filter        # Internal reference name
  title: "Date Range"      # Display label
  type: date_filter        # Filter type
  default_value: "30 days" # Default value
  allow_multiple_values: false
  required: false
  explore: orders          # Explore to use for filter suggestions
  field: orders.created_date  # Field the filter targets
  listens_to_filters: [region_filter]  # This filter updates when others change
```

Filter types:
- `date_filter` — date/time range picker
- `field_filter` — dropdown or search based on a LookML field
- `string_filter` — free-text input

---

## Element Parameters

```lookml
elements:
- title: "My Chart"
  name: unique_element_name   # Must be unique within the dashboard
  model: my_model
  explore: orders
  type: looker_bar            # Visualization type
  fields: [orders.status, orders.count]
  pivots: [orders.status]     # Pivot field
  sorts: [orders.count desc]
  filters:
    orders.status: "complete,pending"
  limit: 500
  column_limit: 50

  # Filter listening
  listen:
    date_filter: orders.created_date   # dashboard_filter_name: view.field

  # Layout (newspaper layout uses 24-column grid)
  row: 0                   # Row position (0-based)
  col: 0                   # Column position (0-23)
  width: 12                # Width in columns (1-24)
  height: 6                # Height in rows

  # Visualization config (vis-specific options)
  plot_size_by_field: false
  stacking: ""
  show_value_labels: true
  legend_position: center
  x_axis_gridlines: false
  y_axis_gridlines: true
  show_view_names: true
  ordering: none
  show_null_labels: false
```

---

## Visualization Types

Common `type` values for dashboard elements:

| Type | Description |
|------|-------------|
| `looker_column` | Bar chart (vertical) |
| `looker_bar` | Bar chart (horizontal) |
| `looker_line` | Line chart |
| `looker_area` | Area chart |
| `looker_pie` | Pie chart |
| `looker_scatter` | Scatter plot |
| `looker_grid` | Data table / grid |
| `looker_single_record` | Single record (one row, all fields as labels) |
| `single_value` | Single KPI value |
| `looker_map` | Map visualization |
| `looker_geo_choropleth` | Choropleth map |
| `looker_funnel` | Funnel chart |
| `looker_waterfall` | Waterfall chart |
| `looker_boxplot` | Box plot |
| `looker_timeline` | Timeline / Gantt |
| `text` | Text / markdown tile |
| `button` | Button element |
| `looker_google_map` | Google Maps |
| `vis` | Custom visualization |

---

## Text and Button Elements

```lookml
# Text tile (markdown supported)
- title: ""
  name: text_header
  type: text
  title_text: "Sales Dashboard"
  body_text: "**Key metrics** for the sales team. Updated daily."
  row: 0
  col: 0
  width: 24
  height: 2

# Button element
- title: ""
  name: link_button
  type: button
  rich_content_json: >
    {"type":"button","text":"View Full Report","url":"https://example.com"}
  row: 2
  col: 0
  width: 4
  height: 2
```

---

## Dashboard with Table Calculations

Elements can include inline table calculations:

```lookml
- title: Revenue by Product
  name: revenue_by_product
  model: my_model
  explore: order_items
  type: looker_bar
  fields:
  - products.category
  - order_items.total_revenue
  - order_items.count
  dynamic_fields:
  - category: table_calculation
    expression: "${order_items.total_revenue} / ${order_items.count}"
    label: Avg Revenue Per Order
    value_format: "$#,##0.00"
    value_format_name: ''
    _kind_hint: measure
    _type_hint: number
  listen:
    date_filter: order_items.created_date
  row: 6
  col: 12
  width: 12
  height: 8
```

---

## Migration Notes

- Tableau dashboard actions (filter actions, highlight actions) map to `listen:` blocks in LookML dashboards.
- Each Tableau worksheet that appears on a dashboard becomes a dashboard `element`.
- The `explore:` in each element must match a LookML explore name — use the primary view name generated during migration.
- Dashboard-level filters with `listen:` blocks on elements replace Tableau's cross-worksheet filter actions.
