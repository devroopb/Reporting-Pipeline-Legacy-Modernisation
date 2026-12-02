
import tempfile
from pathlib import Path

import pandas as pd
from dbfread import DBF


class DBFConnector:
    """Reads legacy dBASE DBF tables."""

    def read(self, source, filename=None):
        dataframe, _ = self.read_with_metadata(source, filename)
        return dataframe

    def read_with_metadata(self, source, filename=None):
        raw_bytes, source_name, source_kind = self._load_source(
            source, filename
        )

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir) / "uploaded_table.dbf"
                temp_path.write_bytes(raw_bytes)

                table = DBF(
                    str(temp_path),
                    encoding="cp1252",
                    char_decode_errors="replace",
                    ignore_missing_memofile=True,
                )

                records = list(table)
                dataframe = pd.DataFrame(
                    records,
                    columns=list(table.field_names),
                )

        except Exception as exc:
            raise ValueError(
                f"Unable to read DBF file: {exc}"
            ) from exc

        if dataframe.empty:
            raise ValueError("The DBF file contains no records.")

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": "DBF",
            "file_size_bytes": len(raw_bytes),
            "record_count": len(dataframe),
            "column_count": len(table.field_names),
            "field_names": list(table.field_names),
            "encoding": "cp1252",
            "deleted_records_included": True,
        }

        return dataframe, metadata

    def _load_source(self, source, filename=None):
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
            or "uploaded_dataset.dbf"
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
            raise TypeError("DBF source must provide bytes.")

        return content, str(source_name), "file_upload"