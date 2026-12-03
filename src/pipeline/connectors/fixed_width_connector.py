from pathlib import Path

import pandas as pd


class FixedWidthConnector:
    """Read fixed-width text records without guessing field boundaries."""

    ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")

    def read(self, source, filename=None):
        return self.read_with_metadata(source, filename)[0]

    def read_with_metadata(self, source, filename=None):
        raw, name, kind = self._load_source(source, filename)
        content, encoding = self._decode(raw)
        lines = content.splitlines()

        if not lines:
            raise ValueError("The fixed-width file contains no records.")

        lengths = [len(line) for line in lines]
        dataframe = pd.DataFrame({
            "record_number": range(1, len(lines) + 1),
            "raw_record": lines,
            "record_length": lengths,
        })

        return dataframe, {
            "source_name": name,
            "source_kind": kind,
            "source_format": "DAT",
            "encoding": encoding,
            "file_size_bytes": len(raw),
            "record_count": len(lines),
            "minimum_record_length": min(lengths),
            "maximum_record_length": max(lengths),
            "consistent_record_length": len(set(lengths)) == 1,
            "field_layout": "Not supplied; records preserved as raw text",
        }

    @classmethod
    def _decode(cls, raw):
        for encoding in cls.ENCODINGS:
            try:
                return raw.decode(encoding), encoding
            except UnicodeDecodeError:
                continue
        raise ValueError("Unable to decode the fixed-width file.")

    @staticmethod
    def _load_source(source, filename=None):
        if isinstance(source, (str, Path)):
            path = Path(source)
            if not path.is_file():
                raise FileNotFoundError(f"File not found: {path}")
            return path.read_bytes(), path.name, "filesystem"

        name = filename or getattr(source, "name", None) or "uploaded_dataset.dat"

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
            raise TypeError("Fixed-width source must provide bytes or text.")

        return content, str(name), "file_upload"