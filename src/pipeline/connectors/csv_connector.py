
from io import StringIO
from pathlib import Path

import pandas as pd


class CSVConnector:
    ENCODINGS = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]

    def read(self, source, filename=None):
        dataframe, _ = self.read_with_metadata(source, filename)
        return dataframe

    def read_with_metadata(self, source, filename=None):
        raw_bytes, source_name, source_kind = self._load_source(
            source,
            filename,
        )

        if Path(source_name).suffix.lower() != ".csv":
            raise ValueError("Only CSV files are currently supported.")

        decoded_content = None
        detected_encoding = None

        for encoding in self.ENCODINGS:
            try:
                decoded_content = raw_bytes.decode(encoding)
                detected_encoding = encoding
                break
            except UnicodeDecodeError:
                continue

        if decoded_content is None:
            raise ValueError("Unable to decode the CSV file.")

        dataframe = pd.read_csv(
            StringIO(decoded_content),
            low_memory=False,
        )

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": "CSV",
            "encoding": detected_encoding,
            "file_size_bytes": len(raw_bytes),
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
            or "uploaded_dataset.csv"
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
            raise TypeError("Source must be a file path or file-like object.")

        if isinstance(content, str):
            content = content.encode("utf-8")

        if not isinstance(content, bytes):
            raise TypeError("CSV source must provide bytes or text.")

        return content, str(source_name), "file_upload"