## ADDED Requirements

### Requirement: Parse simple FIXED LOD formulas deterministically

The system SHALL parse formulas that consist entirely of a single FIXED LOD expression with one or more dimensions and a single aggregate function over a single measure. The parser SHALL extract dimensions, aggregate function name, and measure name as structured output.

#### Scenario: Single-dimension FIXED LOD parsed
- **GIVEN** a formula `{FIXED [Customer ID] : SUM([Sales])}`
- **WHEN** `parse_simple_fixed_lod()` is called
- **THEN** the result contains `dimensions=["customer_id"]`, `aggregate_fn="SUM"`, `measure="sales"`, `raw_dimensions=["Customer ID"]`, `raw_measure="Sales"`

#### Scenario: Multi-dimension FIXED LOD parsed
- **GIVEN** a formula `{FIXED [Region], [Category] : AVG([Profit])}`
- **WHEN** `parse_simple_fixed_lod()` is called
- **THEN** the result contains `dimensions=["region", "category"]`, `aggregate_fn="AVG"`, `raw_dimensions=["Region", "Category"]`

#### Scenario: COUNTD aggregate function recognized
- **GIVEN** a formula `{FIXED [Product ID] : COUNTD([Order ID])}`
- **WHEN** `parse_simple_fixed_lod()` is called
- **THEN** the result contains `aggregate_fn="COUNTD"` and the SQL uses `COUNT(DISTINCT ...)`

#### Scenario: Whitespace variations tolerated
- **GIVEN** a formula `{ FIXED  [Customer ID]  :  SUM( [Sales] ) }`
- **WHEN** `parse_simple_fixed_lod()` is called
- **THEN** parsing succeeds with the same structured output as the compact form

#### Scenario: Non-matching formula returns None
- **GIVEN** a formula `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}`
- **WHEN** `parse_simple_fixed_lod()` is called
- **THEN** the result is `None` (formula is not entirely a simple FIXED LOD)

#### Scenario: INCLUDE LOD returns None
- **GIVEN** a formula `{INCLUDE [Order ID] : SUM([Sales])}`
- **WHEN** `parse_simple_fixed_lod()` is called
- **THEN** the result is `None`

#### Scenario: EXCLUDE LOD returns None
- **GIVEN** a formula `{EXCLUDE [Category] : AVG([Discount])}`
- **WHEN** `parse_simple_fixed_lod()` is called
- **THEN** the result is `None`

#### Scenario: Nested FIXED LOD returns None
- **GIVEN** a formula `{FIXED [Category] : AVG({FIXED [Product] : SUM([Sales])})}`
- **WHEN** `parse_simple_fixed_lod()` is called
- **THEN** the result is `None`

#### Scenario: Supported aggregate functions
- **GIVEN** formulas with aggregate functions SUM, AVG, MIN, MAX, COUNT, COUNTD
- **WHEN** `parse_simple_fixed_lod()` is called for each
- **THEN** all parse successfully

### Requirement: Generate derived-table SQL from parsed FIXED LOD

The system SHALL generate a SQL string suitable for a LookML `derived_table` block from a parsed FIXED LOD result. The SQL SHALL follow the pattern `SELECT <dimensions>, <AGG>(<measure>) AS <alias> FROM ${<parent_view>.SQL_TABLE_NAME} GROUP BY <dim_positions>`.

#### Scenario: Single-dimension SQL generation
- **GIVEN** a parsed result with `dimensions=["customer_id"]`, `aggregate_fn="SUM"`, `measure="sales"`
- **WHEN** `generate_lod_sql()` is called with `parent_view="orders"`
- **THEN** the SQL is `SELECT customer_id, SUM(sales) AS total_sales FROM ${orders.SQL_TABLE_NAME} GROUP BY 1`

#### Scenario: Multi-dimension SQL generation
- **GIVEN** a parsed result with `dimensions=["region", "category"]`, `aggregate_fn="AVG"`, `measure="profit"`
- **WHEN** `generate_lod_sql()` is called with `parent_view="orders"`
- **THEN** the SQL is `SELECT region, category, AVG(profit) AS avg_profit FROM ${orders.SQL_TABLE_NAME} GROUP BY 1, 2`

#### Scenario: COUNTD maps to COUNT(DISTINCT ...)
- **GIVEN** a parsed result with `aggregate_fn="COUNTD"`, `measure="order_id"`
- **WHEN** `generate_lod_sql()` is called
- **THEN** the SQL contains `COUNT(DISTINCT order_id) AS unique_order_id`

#### Scenario: Aggregate alias uses function prefix
- **GIVEN** a parsed result with `aggregate_fn="SUM"`, `measure="sales"`
- **WHEN** `generate_lod_sql()` is called
- **THEN** the aggregate column alias is `total_sales` (SUM→total, AVG→avg, MIN→min, MAX→max, COUNT→count, COUNTD→unique)

### Requirement: Generate derived-table view name from LOD components

The system SHALL produce a descriptive snake_case view name for the derived table following the pattern `{parent_view}_{first_dim}_{agg_prefix}_{measure}`, truncated to a reasonable length.

#### Scenario: View name for single-dimension FIXED LOD
- **GIVEN** parent_view="orders", dimensions=["customer_id"], aggregate_fn="SUM", measure="sales"
- **WHEN** the view name is generated
- **THEN** the result is `orders_customer_id_total_sales`

#### Scenario: View name for multi-dimension FIXED LOD
- **GIVEN** parent_view="orders", dimensions=["region", "category"], aggregate_fn="AVG", measure="profit"
- **WHEN** the view name is generated
- **THEN** the result is `orders_region_category_avg_profit`

### Requirement: Baseline builder emits derived-table views for simple FIXED LODs

The system SHALL expand `build_deterministic_baseline()` to detect fields classified as `lod_expression`, attempt parsing with `parse_simple_fixed_lod()`, and on success: create a derived-table `ViewSchema`-compatible dict, add a `RelationshipSchema`-compatible dict, and reclassify the original field.

#### Scenario: Simple FIXED LOD produces a new derived-table view in baseline
- **GIVEN** a datasource with a field `{FIXED [Customer ID] : SUM([Sales])}` classified as `lod_expression`
- **WHEN** `build_deterministic_baseline()` is called
- **THEN** the output `views` list contains the parent view AND a derived-table view with `sql_table_name=None`

#### Scenario: Simple FIXED LOD produces a relationship in baseline
- **GIVEN** a datasource with a field `{FIXED [Customer ID] : SUM([Sales])}` classified as `lod_expression`
- **WHEN** `build_deterministic_baseline()` is called
- **THEN** the output `relationships` list contains an entry with `left_view=<parent>`, `right_view=<derived_table>`, `join_field="customer_id"`, `relationship="many_to_one"`

#### Scenario: Original LOD field is reclassified as dimension in baseline
- **GIVEN** a datasource with a field `{FIXED [Customer ID] : SUM([Sales])}` classified as `lod_expression`
- **WHEN** `build_deterministic_baseline()` is called
- **THEN** the original field in the parent view has `lookml_type="dimension"`, `sql="${orders_customer_id_total_sales.total_sales}"`, `confidence=1.0`, `needs_human_review=False`

#### Scenario: Non-matching LOD field left unchanged for LLM
- **GIVEN** a datasource with a field `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}` classified as `lod_expression`
- **WHEN** `build_deterministic_baseline()` is called
- **THEN** the field retains `lookml_type="derived_table"`, `needs_human_review=True`, `confidence=0.0` (LLM handles it)

#### Scenario: Multi-dimension FIXED LOD uses comma-separated join_field
- **GIVEN** a datasource with a field `{FIXED [Region], [Category] : SUM([Sales])}`
- **WHEN** `build_deterministic_baseline()` is called
- **THEN** the relationship has `join_field="region, category"`

#### Scenario: Derived-table view has correct fields
- **GIVEN** a parsed FIXED LOD with dimensions=["customer_id"] and aggregate alias "total_sales"
- **WHEN** the derived-table view is created
- **THEN** it contains a dimension field `customer_id` (with `primary_key=True`) and a dimension field `total_sales`

#### Scenario: Baseline output still validates against EnrichedSemanticModel
- **GIVEN** a datasource with simple FIXED LOD fields
- **WHEN** `build_deterministic_baseline()` returns
- **THEN** the output validates as `EnrichedSemanticModel(**result)` without errors

#### Scenario: Multiple FIXED LODs in one datasource produce multiple derived views
- **GIVEN** a datasource with fields `{FIXED [Customer ID] : SUM([Sales])}` and `{FIXED [Region] : AVG([Profit])}`
- **WHEN** `build_deterministic_baseline()` is called
- **THEN** the output contains the parent view plus two derived-table views, each with its own relationship
