import json
from pathlib import Path

import pandas as pd


class JSONConnector:
    """Read JSON and JSON Lines datasets."""

    ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
    SUPPORTED_EXTENSIONS = {".json", ".jsonl"}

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
                f"Unsupported JSON extension: {extension or 'unknown'}"
            )

        content, encoding = self._decode(raw_bytes)

        if extension == ".jsonl":
            dataframe, structure = self._read_jsonl(content)
            source_format = "JSONL"
        else:
            dataframe, structure = self._read_json(content)
            source_format = "JSON"

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": source_format,
            "encoding": encoding,
            "file_size_bytes": len(raw_bytes),
            "data_structure": structure,
        }

        return dataframe, metadata

    @staticmethod
    def _read_json(content):
        try:
            payload = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON at line {exc.lineno}, "
                f"column {exc.colno}: {exc.msg}"
            ) from exc

        if isinstance(payload, list):
            records = payload
            structure = "Top-level array"

        elif isinstance(payload, dict):
            candidates = [
                (key, value)
                for key, value in payload.items()
                if isinstance(value, list)
                and all(isinstance(item, dict) for item in value)
            ]

            if len(candidates) == 1:
                key, records = candidates[0]
                structure = f"Nested record array: {key}"
            else:
                records = [payload]
                structure = "Single JSON object"

        else:
            records = [{"value": payload}]
            structure = "Single JSON value"

        if not records:
            raise ValueError("The JSON file contains no records.")

        if not all(isinstance(record, dict) for record in records):
            raise ValueError(
                "The JSON array contains non-object records. "
                "A tabular structure could not be inferred safely."
            )

        return pd.json_normalize(records, sep="."), structure

    @staticmethod
    def _read_jsonl(content):
        records = []

        for line_number, line in enumerate(content.splitlines(), start=1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSONL record on line {line_number}: {exc.msg}"
                ) from exc

            records.append(
                record if isinstance(record, dict) else {"value": record}
            )

        if not records:
            raise ValueError("The JSONL file contains no records.")

        return (
            pd.json_normalize(records, sep="."),
            "One JSON object per line",
        )

    @classmethod
    def _decode(cls, raw_bytes):
        for encoding in cls.ENCODINGS:
            try:
                return raw_bytes.decode(encoding), encoding
            except UnicodeDecodeError:
                continue

        raise ValueError("Unable to decode the JSON file.")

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
            or "uploaded_dataset.json"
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
            raise TypeError("JSON source must provide bytes or text.")

        return content, str(source_name), "file_upload"