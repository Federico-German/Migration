"""Structured error types for Tableau ingestion."""


class UnsupportedFileTypeError(Exception):
    """Raised when the input file has an extension that is neither .twb nor .twbx."""

    def __init__(self, extension: str) -> None:
        self.extension = extension
        super().__init__(
            f"Unsupported file type: {extension!r}. Expected .twb or .twbx.")


class TableauParseError(Exception):
    """Raised when a .twb file contains invalid or unparseable XML."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class MissingWorkbookError(Exception):
    """Raised when a .twbx archive contains no .twb file."""

    def __init__(self) -> None:
        super().__init__("The .twbx archive does not contain a .twb workbook file.")


class MissingDatasourceError(Exception):
    """Raised when a .tdsx archive contains no .tds file."""

    def __init__(self) -> None:
        super().__init__(
            "The .tdsx archive does not contain a .tds data source file."
        )


class NoTableauFilesError(Exception):
    """Raised when a folder contains no Tableau files (.twb, .twbx, .tds, .tdsx)."""

    def __init__(self, folder: str) -> None:
        self.folder = folder
        super().__init__(
            f"No Tableau files found in folder: {folder!r}. "
            "Expected at least one .twb/.twbx or .tds/.tdsx file."
        )
