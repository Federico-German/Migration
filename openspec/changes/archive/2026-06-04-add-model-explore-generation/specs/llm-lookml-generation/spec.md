## MODIFIED Requirements

### Requirement: LLM-driven LookML generation
The generate phase SHALL use the LLM to produce LookML files directly from the enriched semantic model, replacing template-based rendering. The LLM SHALL use the full workbook context (all views, relationships, classifications) to generate contextually appropriate LookML. Additionally, the generate phase SHALL produce a model file with explore definitions after all view files are generated.

#### Scenario: View file generated with meaningful content
- **WHEN** the enriched semantic model contains a view with classified fields
- **THEN** the LLM generates a `.view.lkml` file with appropriate dimensions, measures, dimension_groups, labels, descriptions, and SQL expressions

#### Scenario: Model file generated with explores
- **WHEN** the enriched semantic model contains views with inferred or explicit relationships
- **THEN** the generate phase produces a `.model.lkml` file with explore definitions including joins with correct relationship types and `sql_on` clauses

#### Scenario: Model file generated without relationships
- **WHEN** the enriched semantic model contains views but no relationships
- **THEN** the generate phase produces a `.model.lkml` file with simple explore definitions (no joins) for each view

#### Scenario: Unsupported fields excluded from LookML
- **WHEN** a field is classified as unsupported or needs_human_review
- **THEN** it is NOT emitted as valid LookML; instead it is documented in the migration report
