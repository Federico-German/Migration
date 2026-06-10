## ADDED Requirements

### Requirement: Accept Tableau data source files

The system SHALL accept Tableau `.tds` and `.tdsx` files as input and produce a parsed XML representation of the data source for downstream extraction.

#### Scenario: Parse a .tds file
- **GIVEN** a valid `.tds` file containing a `<datasource>` root element
- **WHEN** `load_datasource()` is called with the file path
- **THEN** the system parses it as Tableau XML and returns a `TableauDocument` with a `<datasource>` root

#### Scenario: Extract and parse a .tdsx file
- **GIVEN** a valid `.tdsx` file (zip archive containing a `.tds` file)
- **WHEN** `load_datasource()` is called with the file path
- **THEN** the system extracts the zip, locates the contained `.tds`, and returns a `TableauDocument` with a `<datasource>` root

#### Scenario: .tdsx archive with no .tds inside
- **GIVEN** a `.tdsx` file whose archive does not contain a `.tds` file
- **WHEN** `load_datasource()` is called
- **THEN** the system raises a `MissingDatasourceError`

#### Scenario: Unsupported extension rejected
- **GIVEN** a file with an extension that is not `.tds` or `.tdsx`
- **WHEN** `load_datasource()` is called
- **THEN** the system raises `UnsupportedFileTypeError`

### Requirement: Extract inventory from standalone TDS

The system SHALL extract a `DatasourceInventory` from a `TableauDocument` whose root element is `<datasource>`, reusing the same field, calculated field, parameter, and drill-path extraction logic used for workbook-embedded datasources.

#### Scenario: Fields extracted from TDS
- **GIVEN** a TDS file with `<column>` elements defining fields
- **WHEN** `extract_datasource_file()` is called
- **THEN** the returned `DatasourceInventory` contains the fields with name, datatype, role, and aggregation

#### Scenario: Calculated fields extracted from TDS
- **GIVEN** a TDS file with `<column>` elements containing `<calculation>` children
- **WHEN** `extract_datasource_file()` is called
- **THEN** the returned `DatasourceInventory` contains the calculated fields with formula and referenced fields

#### Scenario: Parameters extracted from TDS
- **GIVEN** a TDS file with `<column>` elements that have `param-domain-type` attributes
- **WHEN** `extract_datasource_file()` is called
- **THEN** the returned `DatasourceInventory` contains the parameters (not in fields or calculated_fields)

#### Scenario: Connection metadata extracted from TDS
- **GIVEN** a TDS file with a `<connection>` element containing class, dbname, server attributes
- **WHEN** `extract_datasource_file()` is called
- **THEN** the returned `DatasourceInventory` has `connection_class`, `dbname`, and `server` populated

#### Scenario: Drill paths extracted from TDS
- **GIVEN** a TDS file with `<drill-paths>` containing `<drill-path>` elements
- **WHEN** `extract_datasource_file()` is called
- **THEN** the returned `DatasourceInventory` contains the drill paths with names and field lists

#### Scenario: Invalid root element rejected
- **GIVEN** a `.tds` file whose root element is `<workbook>` instead of `<datasource>`
- **WHEN** `extract_datasource_file()` is called
- **THEN** the system raises `TableauParseError` indicating the expected root element

### Requirement: TDS ingestion is deterministic and side-effect free

The system SHALL produce identical results for identical TDS input and SHALL NOT call OpenAI or any external service during TDS ingestion.

#### Scenario: Identical TDS input produces identical output
- **WHEN** the same `.tds` file is parsed and extracted twice
- **THEN** the resulting `DatasourceInventory` objects are structurally equal

#### Scenario: No LLM calls during TDS ingestion
- **WHEN** TDS loading or extraction runs
- **THEN** no OpenAI provider method is invoked
