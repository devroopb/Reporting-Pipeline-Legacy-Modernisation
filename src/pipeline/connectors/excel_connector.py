from io import BytesIO
from pathlib import Path

import pandas as pd


class ExcelConnector:
    """Read legacy and modern Excel workbooks."""

    SUPPORTED_EXTENSIONS = {".xlsx", ".xls", ".xlsm"}

    def read(self, source, filename=None):
        dataframe, _ = self.read_with_metadata(source, filename)
        return dataframe

    def read_with_metadata(self, source, filename=None):
        raw_bytes, source_name, source_kind = self._load_source(
            source, filename
        )

        extension = Path(source_name).suffix.lower()

        if extension not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported spreadsheet extension: {extension or 'unknown'}"
            )

        with pd.ExcelFile(BytesIO(raw_bytes)) as workbook:
            sheet_names = workbook.sheet_names

            if not sheet_names:
                raise ValueError(
                    "The Excel workbook contains no worksheets."
                )

            selected_sheet = sheet_names[0]
            dataframe = pd.read_excel(
                workbook,
                sheet_name=selected_sheet,
            )

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": extension.lstrip(".").upper(),
            "file_size_bytes": len(raw_bytes),
            "sheet_names": sheet_names,
            "selected_sheet": selected_sheet,
        }

        return dataframe, metadata

    @staticmethod
    def _load_source(source, filename=None):
        if isinstance(source, (str, Path)):
            path = Path(source)

            if not path.exists():
                raise FileNotFoundError(f"File not found: {path}")

            if not path.is_file():
                raise ValueError(f"Not a file: {path}")

            return path.read_bytes(), path.name, "filesystem"

        source_name = (
            filename
            or getattr(source, "name", None)
            or "uploaded_workbook.xlsx"
        )

        if hasattr(source, "getvalue"):
            content = source.getvalue()

        elif hasattr(source, "read"):
            if hasattr(source, "seek"):
                source.seek(0)

            content = source.read()

            if hasattr(source, "seek"):
                source.seek(0)

        else:
            raise TypeError(
                "Source must be a file path or file-like object."
            )

        if not isinstance(content, bytes):
            raise TypeError("Excel source must provide bytes.")

        return content, str(source_name), "file_upload"