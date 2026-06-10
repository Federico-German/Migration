## ADDED Requirements

### Requirement: Discover Tableau files in an input folder

The system SHALL scan a folder for Tableau files by extension and return the discovered paths. It SHALL find `.twb`/`.twbx` files (workbooks) and `.tds`/`.tdsx` files (data sources) separately.

#### Scenario: Folder with both TWB and TDS
- **GIVEN** a folder containing `sales.twbx` and `sales_data.tdsx`
- **WHEN** `scan_input_folder()` is called
- **THEN** the result has `twb_path` pointing to `sales.twbx` and `tds_path` pointing to `sales_data.tdsx`, with no warnings about missing files

#### Scenario: Folder with TWB only
- **GIVEN** a folder containing `sales.twbx` and no `.tds`/`.tdsx` files
- **WHEN** `scan_input_folder()` is called
- **THEN** `twb_path` is set, `tds_path` is `None`, and warnings contain a message about no data source file found

#### Scenario: Folder with TDS only
- **GIVEN** a folder containing `sales_data.tds` and no `.twb`/`.twbx` files
- **WHEN** `scan_input_folder()` is called
- **THEN** `tds_path` is set, `twb_path` is `None`, and warnings contain a message about no workbook file found

#### Scenario: Empty folder
- **GIVEN** a folder containing no Tableau files
- **WHEN** `scan_input_folder()` is called
- **THEN** the system raises `NoTableauFilesError`

#### Scenario: First file wins when multiple of same type exist
- **GIVEN** a folder containing `a.twb`, `b.twb`, and `data.tds`
- **WHEN** `scan_input_folder()` is called
- **THEN** `twb_path` points to one of the `.twb` files and a warning notes that multiple workbooks were found

#### Scenario: Case-insensitive extension matching
- **GIVEN** a folder containing `Sales.TWB` and `Data.TDS`
- **WHEN** `scan_input_folder()` is called
- **THEN** both files are discovered correctly

### Requirement: Folder discovery returns a structured result

The system SHALL return a `ScanResult` dataclass with `twb_path: Path | None`, `tds_path: Path | None`, and `warnings: list[str]`.

#### Scenario: ScanResult fields populated
- **GIVEN** a folder with `report.twbx` and `metrics.tdsx`
- **WHEN** `scan_input_folder()` is called
- **THEN** the returned `ScanResult` has `twb_path == folder/report.twbx`, `tds_path == folder/metrics.tdsx`, `warnings == []`
