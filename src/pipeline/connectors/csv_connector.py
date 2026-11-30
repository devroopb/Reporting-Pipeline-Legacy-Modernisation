
from pathlib import Path

import pandas as pd


class CSVConnector:
    """Generic CSV ingestion connector."""

    def read(self, file_path: str) -> pd.DataFrame:
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        if path.suffix.lower() != ".csv":
            raise ValueError(f"Unsupported file format: {path.suffix}")

        encodings = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]

        for encoding in encodings:
            try:
                return pd.read_csv(
                    path,
                    encoding=encoding,
                    low_memory=False
                )
            except UnicodeDecodeError:
                continue

        raise ValueError(f"Could not decode CSV file: {path}")
