## ADDED Requirements

### Requirement: Run pass/fail validation checks on generated artifacts

The system SHALL run a set of validation checks against the generated output directory and SHALL produce a `validation_report.md` summarizing passed and failed checks.

#### Scenario: Validation report is produced
- **WHEN** validation runs against an output directory
- **THEN** `reports/validation_report.md` is written and contains a summary section listing each check and its pass/fail status

### Requirement: Required-artifact existence check

The system SHALL fail validation when any required artifact from the `migration-reporting` capability is missing.

#### Scenario: Missing required artifact fails validation
- **WHEN** any required artifact is missing under the output directory
- **THEN** the validation report records the specific missing path and the overall status is `failed`

### Requirement: Semantic graph completeness check

The system SHALL verify that every object in the normalized semantic model has a corresponding node in `semantic_graph.json`, and that every recorded dependency is represented as an edge.

#### Scenario: Missing node in graph fails validation
- **WHEN** an object exists in the normalized model but has no corresponding node in the graph
- **THEN** validation fails and records the offending object ID

### Requirement: LookML syntax sanity check

The system SHALL parse each generated `.lkml` file for basic syntax sanity (block balance, identifier validity, required parameters present) and SHALL fail validation when a file does not parse. Additionally, the system SHALL detect aggregate function calls (`SUM`, `COUNT`, `AVG`, `MIN`, `MAX`, `COUNT_DISTINCT`) inside `dimension:` blocks and report them as errors. The `type:` keyword checker SHALL recognize both field types (dimension/measure), dashboard visualization types, and dashboard filter types.

#### Scenario: Malformed LookML fails validation
- **WHEN** a generated `.lkml` file does not pass the syntax-sanity parser
- **THEN** validation fails and the report references the file and the failure location

#### Scenario: Aggregate function in dimension block fails validation
- **WHEN** a generated `.lkml` file contains a `dimension:` block whose `sql:` line includes `SUM(`, `COUNT(`, `AVG(`, `MIN(`, or `MAX(`
- **THEN** validation fails with a message identifying the dimension name and the aggregate function found

#### Scenario: Aggregate function in measure block passes validation
- **WHEN** a generated `.lkml` file contains a `measure:` block whose `sql:` line includes aggregate functions
- **THEN** validation passes (aggregates in measures are valid LookML)

#### Scenario: ELSEIF keyword in sql block fails validation
- **WHEN** a generated `.lkml` file contains a dimension or measure block whose `sql:` expression includes the keyword `ELSEIF`
- **THEN** validation fails with a message identifying the block name and the invalid keyword

#### Scenario: Valid CASE WHEN in sql block passes validation
- **WHEN** a generated `.lkml` file contains a block whose `sql:` expression uses `CASE WHEN ... WHEN ... ELSE ... END` (no ELSEIF)
- **THEN** the Tableau-keyword check passes

#### Scenario: ELSEIF in description does not fail validation
- **WHEN** a generated `.lkml` file contains the string `ELSEIF` only inside a `description:` field (not in `sql:`)
- **THEN** validation passes — only `sql:` expressions are checked for invalid keywords

#### Scenario: Dashboard visualization type passes validation
- **WHEN** a `.dashboard.lkml` file contains `type: looker_bar` in a dashboard element
- **THEN** validation passes — `looker_bar` is a recognized dashboard visualization type

#### Scenario: Dashboard single_value type passes validation
- **WHEN** a `.dashboard.lkml` file contains `type: single_value` in a dashboard element
- **THEN** validation passes — `single_value` is a recognized dashboard visualization type

#### Scenario: Dashboard filter type passes validation
- **WHEN** a `.dashboard.lkml` file contains `type: date_filter` in a dashboard filter block
- **THEN** validation passes — `date_filter` is a recognized dashboard filter type

#### Scenario: Unknown dashboard type fails validation
- **WHEN** a `.dashboard.lkml` file contains `type: looker_invalid_viz` in a dashboard element
- **THEN** validation fails with "Unknown LookML type: 'looker_invalid_viz'"

### Requirement: No unsupported calculation emitted as valid LookML

The system SHALL fail validation when any field classified `unsupported` or `needs_human_review` appears as a LookML `dimension`, `measure`, or `dimension_group` block in any generated `.lkml` file.

#### Scenario: Unsupported field accidentally emitted
- **WHEN** a `.lkml` file contains a block whose identifier maps to an unsupported field
- **THEN** validation fails with a message naming the field and the file

### Requirement: No duplicate normalized identifiers within scope

The system SHALL fail validation when two normalized objects share an identifier within the same scope (e.g., two dimensions with the same name in the same view).

#### Scenario: Duplicate normalized identifiers
- **WHEN** two objects in the same scope share a normalized identifier
- **THEN** validation fails and names both source objects

### Requirement: Risky items must have decision records

The system SHALL fail validation when any item classified as `unsupported`, `needs_human_review`, or as a known risk category (LOD expression, table calculation, fanout-prone measure) lacks a corresponding entry in the decision log.

#### Scenario: Risky item without decision
- **WHEN** a risky item has no matching decision-log entry
- **THEN** validation fails and references the object ID

### Requirement: LLM-assisted outputs must have audit records

The system SHALL fail validation when any migration decision recorded as LLM-assisted lacks a matching record in `llm/llm_audit_log.json`.

#### Scenario: Missing audit record for LLM-assisted decision
- **WHEN** a decision-log entry has `provider: openai` but no matching audit record
- **THEN** validation fails and references the decision ID

### Requirement: Sensitive metadata must not appear in outputs or prompts

The system SHALL fail validation when known-sensitive fields (API keys, database passwords, connection strings, recorded prompts containing such fields) appear in any file under the output directory.

#### Scenario: Sensitive metadata detected
- **WHEN** validation scans output files and finds a matching pattern for a known-sensitive value
- **THEN** validation fails and reports the file and pattern category (without echoing the matched value)

### Requirement: Validation is deterministic and LLM-free

The system SHALL NOT call OpenAI during validation, and SHALL produce identical validation results for identical input directories.

#### Scenario: No LLM calls during validation
- **WHEN** validation runs
- **THEN** no OpenAI provider method is invoked
