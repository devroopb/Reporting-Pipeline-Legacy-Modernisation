
from pathlib import Path

import pandas as pd


class FixedWidthConnector:
    """Reads fixed-width text records without guessing field boundaries."""

    ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")

    def read(self, source, filename=None):
        dataframe, _ = self.read_with_metadata(source, filename)
        return dataframe

    def read_with_metadata(self, source, filename=None):
        raw_bytes, source_name, source_kind = self._load_source(
            source, filename
        )

        content, encoding = self._decode(raw_bytes)
        lines = content.splitlines()

        if not lines:
            raise ValueError("The fixed-width file contains no records.")

        dataframe = pd.DataFrame({
            "record_number": range(1, len(lines) + 1),
            "raw_record": lines,
            "record_length": [len(line) for line in lines],
        })

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": "DAT",
            "encoding": encoding,
            "file_size_bytes": len(raw_bytes),
            "record_count": len(dataframe),
            "minimum_record_length": int(dataframe["record_length"].min()),
            "maximum_record_length": int(dataframe["record_length"].max()),
            "consistent_record_length": bool(
                dataframe["record_length"].nunique() == 1
            ),
            "field_layout": "Not supplied; records preserved as raw text",
        }

        return dataframe, metadata

    @classmethod
    def _decode(cls, raw_bytes):
        for encoding in cls.ENCODINGS:
            try:
                return raw_bytes.decode(encoding), encoding
            except UnicodeDecodeError:
                continue

        raise ValueError("Unable to decode the fixed-width file.")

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
            or "uploaded_dataset.dat"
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

        if isinstance(content, str):
            content = content.encode("utf-8")

        if not isinstance(content, bytes):
            raise TypeError("Fixed-width source must provide bytes or text.")

        return content, str(source_name), "file_upload"