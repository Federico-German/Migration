## ADDED Requirements

### Requirement: Generate model file in agent pipeline
The agent generate phase SHALL produce a `migrated.model.lkml` file containing a `connection:` declaration, `include:` directives for each generated view, and an `explore:` block for each view.

#### Scenario: Model file produced after views
- **WHEN** the agent generate phase completes and has generated one or more view files
- **THEN** `generated_artifacts` contains an entry for `migrated.model.lkml` with valid LookML model content

#### Scenario: Model includes connection declaration
- **WHEN** the model file is generated
- **THEN** it contains a `connection:` line with a value derived from workbook metadata

#### Scenario: Model includes all view files
- **WHEN** the generate phase produced view files for views named `orders` and `customers`
- **THEN** the model file contains `include: "/views/orders.view.lkml"` and `include: "/views/customers.view.lkml"`

#### Scenario: Model includes explore per view
- **WHEN** the generate phase produced view files for views named `orders` and `customers`
- **THEN** the model file contains `explore: orders { ... }` and `explore: customers { ... }` blocks with labels

### Requirement: Include joins in explores from relationships
The agent generate phase SHALL include `join:` blocks in explores when the semantic model contains relationship data.

#### Scenario: Relationship produces join block
- **WHEN** the semantic model contains a relationship from `order_items` to `orders` with type `many_to_one` and sql_on `${order_items.order_id} = ${orders.id}`
- **THEN** the `explore: order_items` block contains a `join: orders` block with `relationship: many_to_one` and the `sql_on` clause

#### Scenario: No relationships produces simple explores
- **WHEN** the semantic model contains no relationships
- **THEN** each explore block contains only the label and no join blocks

### Requirement: Model file validated alongside views
The validate phase SHALL check the model file in `generated_artifacts` for syntax validity (brace balance, double-semicolons) just as it checks view files.

#### Scenario: Invalid model file caught by validation
- **WHEN** the model file has unbalanced braces
- **THEN** the validate phase reports it as a validation error and sets `needs_refinement` to true
