## ADDED Requirements

### Requirement: Accept Tableau workbook files

The system SHALL accept Tableau `.twb` and `.twbx` files as input and produce a parsed XML representation of the workbook for downstream stages.

#### Scenario: Parse a .twb file
- **WHEN** the user passes a path to a valid `.twb` file
- **THEN** the system parses it as Tableau XML and returns a structured document object usable by downstream extraction

#### Scenario: Extract and parse a .twbx file
- **WHEN** the user passes a path to a valid `.twbx` file
- **THEN** the system extracts the zip package, locates the contained `.twb`, and returns a structured document object usable by downstream extraction

### Requirement: Reject unsupported and malformed inputs with structured errors

The system SHALL return structured, typed errors for unsupported file types, malformed Tableau XML, and `.twbx` archives that do not contain a workbook, without raising unhandled exceptions to the caller.

#### Scenario: Unsupported file type
- **WHEN** the user passes a file path whose extension is neither `.twb` nor `.twbx`
- **THEN** the system returns a structured `UnsupportedFileTypeError` identifying the offending extension and does not attempt to parse

#### Scenario: Malformed .twb XML
- **WHEN** the user passes a `.twb` file containing invalid XML
- **THEN** the system returns a structured `TableauParseError` referencing the parse location and does not crash

#### Scenario: .twbx archive with no workbook inside
- **WHEN** the user passes a `.twbx` file whose archive does not contain a `.twb`
- **THEN** the system returns a structured `MissingWorkbookError` and does not write any partial output

### Requirement: Ingestion is deterministic and side-effect free

The system SHALL produce identical parsed document objects for identical input files across runs and SHALL NOT call OpenAI or any external network service during ingestion or parsing.

#### Scenario: Identical input produces identical parse
- **WHEN** the same `.twb` file is parsed twice in two separate runs
- **THEN** the resulting parsed document objects are structurally equal

#### Scenario: No LLM calls during parsing
- **WHEN** ingestion or parsing is exercised
- **THEN** no OpenAI provider method is invoked
