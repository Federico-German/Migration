## ADDED Requirements

### Requirement: Curated markdown knowledge base
The system SHALL include a curated knowledge base of markdown files under `src/tableau_migrate/knowledge/` organized into three categories: Tableau functions/concepts (~8-10 files), LookML syntax/patterns (~5-7 files), and migration-specific mappings (~2-3 files).

#### Scenario: Tableau function reference files exist
- **WHEN** the knowledge base is loaded
- **THEN** markdown files exist covering: aggregation functions, table calculation functions, LOD expressions, string functions, date functions, logical functions, type conversion functions, and Tableau-specific behavior (addressing/partitioning)

#### Scenario: LookML syntax reference files exist
- **WHEN** the knowledge base is loaded
- **THEN** markdown files exist covering: dimensions, measures, dimension groups, derived tables, explores and joins, naming conventions, and common patterns

#### Scenario: Migration mapping reference files exist
- **WHEN** the knowledge base is loaded
- **THEN** markdown files exist covering: Tableau-to-LookML type mapping, common migration pitfalls, and unsupported patterns

### Requirement: Tableau function reference content
Each Tableau function reference file SHALL include: function syntax, semantics, migration impact (supported/unsupported/risky), recommended action for migration, and common patterns.

#### Scenario: Table calculation function is documented as unsupported
- **WHEN** the agent looks up `WINDOW_SUM` in the Tableau docs
- **THEN** the reference states it is a table calculation, unsupported for LookML migration, with an explanation that it depends on viz-level addressing/partitioning

#### Scenario: LOD expression is documented as high-risk
- **WHEN** the agent looks up `FIXED` LOD expression in the Tableau docs
- **THEN** the reference explains FIXED semantics, marks migration risk as HIGH, and suggests derived table as a possible LookML approach

#### Scenario: Supported function includes SQL mapping
- **WHEN** the agent looks up `SUM` in the Tableau docs
- **THEN** the reference shows it maps directly to SQL SUM and LookML `type: sum`

### Requirement: LookML syntax reference content
Each LookML syntax reference file SHALL include: LookML syntax with all relevant parameters, type options, examples, and migration-relevant notes.

#### Scenario: Measure reference covers all types
- **WHEN** the agent looks up LookML measure syntax
- **THEN** the reference lists types (sum, count, count_distinct, average, number, etc.) with when to use each

#### Scenario: Dimension group reference covers timeframes
- **WHEN** the agent looks up LookML dimension_group syntax
- **THEN** the reference includes `type: time`, `timeframes` parameter, `convert_tz`, and `datatype` options

### Requirement: search_tableau_docs tool
The system SHALL expose a `search_tableau_docs(query: str) -> str` LangGraph tool that searches the Tableau knowledge base and returns relevant content chunks.

#### Scenario: Query matches function name
- **WHEN** the agent calls `search_tableau_docs("WINDOW_SUM")`
- **THEN** the tool returns the content from the table calculation functions reference file containing WINDOW_SUM documentation

#### Scenario: Query matches concept
- **WHEN** the agent calls `search_tableau_docs("LOD expression FIXED")`
- **THEN** the tool returns the content from the LOD expressions reference file

#### Scenario: No match returns helpful message
- **WHEN** the agent calls `search_tableau_docs("nonexistent_function")`
- **THEN** the tool returns a message indicating no relevant documentation was found

### Requirement: search_lookml_docs tool
The system SHALL expose a `search_lookml_docs(query: str) -> str` LangGraph tool that searches the LookML knowledge base and returns relevant content chunks.

#### Scenario: Query matches LookML syntax
- **WHEN** the agent calls `search_lookml_docs("dimension_group time")`
- **THEN** the tool returns the content from the dimension groups reference file

#### Scenario: Query matches migration pattern
- **WHEN** the agent calls `search_lookml_docs("aggregate ratio measure")`
- **THEN** the tool returns the content from common patterns or migration mapping file covering aggregate ratio → LookML measure

### Requirement: Backend-agnostic tool interface
The `search_tableau_docs` and `search_lookml_docs` tools SHALL have a stable interface (`query: str -> str`) that does not change when the search backend is swapped from keyword matching to embedding-based retrieval.

#### Scenario: Keyword search backend
- **WHEN** the system uses the default keyword search backend
- **THEN** the tool signature and return format are the same as they would be with an embedding backend

#### Scenario: Search implementation is swappable
- **WHEN** the search implementation is replaced with an embedding-based backend
- **THEN** the agent code and tool definitions require no changes

### Requirement: Dashboard syntax knowledge file
The LookML knowledge base SHALL include a `dashboards.md` file at `knowledge/lookml/syntax/dashboards.md` covering LookML dashboard syntax: dashboard structure, filter parameters, element parameters, visualization types, listen blocks, layout grid, and text/button elements.

#### Scenario: search_lookml_docs finds dashboard filter documentation
- **WHEN** `search_lookml_docs("dashboard filter listen")` is called
- **THEN** the returned content includes documentation about dashboard `listen` blocks and filter parameters

#### Scenario: search_lookml_docs finds visualization types
- **WHEN** `search_lookml_docs("looker_bar looker_pie looker_line dashboard")` is called
- **THEN** the returned content includes a reference of LookML dashboard visualization types

#### Scenario: Dashboard file is loaded by existing search infrastructure
- **WHEN** the knowledge base markdown files are loaded from `knowledge/lookml/syntax/`
- **THEN** `dashboards.md` is included in the loaded document set without any code changes to `search.py`

### Requirement: LookML reference file relocated to knowledge directory
The `lookml-reference.txt` file SHALL reside at `src/tableau_migrate/knowledge/lookml/lookml-reference.txt` rather than the repository root.

#### Scenario: Reference file exists in knowledge directory
- **WHEN** the repository is checked out
- **THEN** `src/tableau_migrate/knowledge/lookml/lookml-reference.txt` exists
- **AND** `lookml-reference.txt` does NOT exist at the repository root
