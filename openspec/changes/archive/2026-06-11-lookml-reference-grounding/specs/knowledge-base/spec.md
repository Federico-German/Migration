## ADDED Requirements

### Requirement: Dashboard syntax knowledge file
The LookML knowledge base SHALL include a `dashboards.md` file at `knowledge/lookml/syntax/dashboards.md` covering LookML dashboard syntax: dashboard structure, filter parameters, element parameters, visualization types, listen blocks, layout grid, and text/button elements.

#### Scenario: search_lookml_docs finds dashboard filter documentation
- **WHEN** `search_lookml_docs("dashboard filter listen")` is called
- **THEN** the returned content includes documentation about dashboard `listen` blocks and filter parameters

#### Scenario: search_lookml_docs finds visualization types
- **WHEN** `search_lookml_docs("dashboard visualization type looker_bar")` is called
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
