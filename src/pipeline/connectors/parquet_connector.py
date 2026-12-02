
from io import BytesIO
from pathlib import Path

import pandas as pd


class ParquetConnector:
    """Reads Apache Parquet files."""

    def read(self, source, filename=None):
        dataframe, _ = self.read_with_metadata(source, filename)
        return dataframe

    def read_with_metadata(self, source, filename=None):
        raw_bytes, source_name, source_kind = self._load_source(
            source, filename
        )

        try:
            dataframe = pd.read_parquet(
                BytesIO(raw_bytes),
                engine="pyarrow",
            )
        except Exception as exc:
            raise ValueError(
                f"Unable to read Parquet file: {exc}"
            ) from exc

        if dataframe.empty:
            raise ValueError("The Parquet file contains no records.")

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": "PARQUET",
            "file_size_bytes": len(raw_bytes),
            "record_count": len(dataframe),
            "column_count": len(dataframe.columns),
            "columns": [str(column) for column in dataframe.columns],
            "data_types": {
                str(column): str(dtype)
                for column, dtype in dataframe.dtypes.items()
            },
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
            or "uploaded_dataset.parquet"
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
            raise TypeError("Parquet source must provide bytes.")

        return content, str(source_name), "file_upload"