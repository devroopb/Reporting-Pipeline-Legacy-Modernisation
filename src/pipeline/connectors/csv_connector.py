import csv
from io import StringIO
from pathlib import Path

import pandas as pd


class CSVConnector:
    """Read CSV, TSV and delimited TXT files."""

    ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
    DELIMITERS = (",", "\t", ";", "|")
    SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".txt"}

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
                f"Unsupported delimited file extension: {extension or 'unknown'}"
            )

        content, encoding = self._decode(raw_bytes)
        delimiter = self._detect_delimiter(content, extension)

        dataframe = pd.read_csv(
            StringIO(content),
            sep=delimiter,
            low_memory=False,
        )

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": extension.lstrip(".").upper(),
            "encoding": encoding,
            "delimiter": self._delimiter_name(delimiter),
            "file_size_bytes": len(raw_bytes),
        }

        return dataframe, metadata

    @classmethod
    def _decode(cls, raw_bytes):
        for encoding in cls.ENCODINGS:
            try:
                return raw_bytes.decode(encoding), encoding
            except UnicodeDecodeError:
                continue

        raise ValueError("Unable to decode the uploaded text file.")

    @classmethod
    def _detect_delimiter(cls, content, extension):
        if extension == ".tsv":
            return "\t"

        try:
            dialect = csv.Sniffer().sniff(
                content[:65536],
                delimiters="".join(cls.DELIMITERS),
            )
            return dialect.delimiter

        except csv.Error:
            if extension == ".csv":
                return ","

            raise ValueError(
                "Could not reliably detect the delimiter in this TXT file. "
                "The file may use a fixed-width or unsupported layout."
            )

    @staticmethod
    def _delimiter_name(delimiter):
        return {
            ",": "Comma",
            "\t": "Tab",
            ";": "Semicolon",
            "|": "Pipe",
        }.get(delimiter, delimiter)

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
            raise TypeError(
                "Source must be a file path or file-like object."
            )

        if isinstance(content, str):
            content = content.encode("utf-8")

        if not isinstance(content, bytes):
            raise TypeError("Text source must provide bytes or text.")

        return content, str(source_name), "file_upload"