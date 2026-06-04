## ADDED Requirements

### Requirement: Tableau MCP Server connection via langchain-mcp-adapters
The system SHALL connect to the official Tableau MCP Server using `langchain-mcp-adapters` `MultiServerMCPClient` with stdio transport (`npx tableau-mcp`). MCP tools SHALL be converted to LangChain-compatible tools and added to the LangGraph `ToolNode`.

#### Scenario: MCP client connects with valid credentials
- **WHEN** Tableau Server credentials (server, site, PAT name, PAT value) are provided in config or environment variables
- **THEN** the system starts the Tableau MCP server as a subprocess and loads all available tools

#### Scenario: MCP client is optional
- **WHEN** no Tableau Server credentials are provided
- **THEN** the system runs in offline mode without MCP tools and does not attempt to start the MCP server

#### Scenario: MCP tools are available to the agent
- **WHEN** the MCP client is connected
- **THEN** tools like `list-datasources`, `get-datasource-metadata`, `query-datasource`, `list-workbooks`, and `get-workbook` are available in the agent's tool set

### Requirement: Three input modes
The system SHALL support three input modes: offline (`.twb`/`.twbx` file only), live (Tableau Server/Cloud via MCP only), and both (`.twb` file + MCP enrichment).

#### Scenario: Offline mode with .twb file
- **WHEN** the user provides a `.twb` or `.twbx` file path and no Tableau Server credentials
- **THEN** the agent uses `read_twb_file` to extract the raw inventory and proceeds without MCP tools

#### Scenario: Live mode with Tableau Server
- **WHEN** the user provides Tableau Server credentials and a datasource name (no local file)
- **THEN** the agent uses `tableau_list_datasources` and `tableau_get_metadata` to extract metadata from the live server

#### Scenario: Both mode with file and server
- **WHEN** the user provides both a `.twb` file and Tableau Server credentials
- **THEN** the agent uses the local file for structure and MCP for enrichment (descriptions, relationships, data categories, aggregation defaults)

### Requirement: Rich metadata from get-datasource-metadata
The system SHALL use `get-datasource-metadata` to retrieve field metadata including data types, roles, data categories (`NOMINAL`, `QUANTITATIVE`, `ORDINAL`), default aggregations, column classes (`COLUMN` vs `CALCULATION`), logical table groupings, logical table relationships (join keys), datasource descriptions, and parameters.

#### Scenario: Relationships extracted from MCP metadata
- **WHEN** the datasource model includes `logicalTableRelationships`
- **THEN** the agent uses the explicit join keys to generate LookML explore joins instead of inferring relationships

#### Scenario: Data categories inform classification
- **WHEN** a field has `dataCategory: "QUANTITATIVE"` and `defaultAggregation: "SUM"`
- **THEN** the agent classifies it as a measure with higher confidence than XML-only inference

### Requirement: Data validation via query-datasource
The system SHALL optionally use `query-datasource` to validate migration assumptions by querying live data.

#### Scenario: Agent queries data to verify field nullability
- **WHEN** the agent is considering a field for a NOT NULL constraint or NULLIF protection
- **THEN** it can call `query-datasource` to check sample data for null values

#### Scenario: Query failures do not block migration
- **WHEN** a `query-datasource` call fails (timeout, permission error)
- **THEN** the agent logs a warning and proceeds without the validation data
