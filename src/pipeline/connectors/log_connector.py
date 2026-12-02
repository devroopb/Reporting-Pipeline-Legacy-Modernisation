
import gzip
import re
from pathlib import Path

import pandas as pd


class LogConnector:
    """Reads Apache/NASA-style HTTP access logs."""

    LOG_PATTERN = re.compile(
        r'^(?P<client_host>\S+)\s+'
        r'\S+\s+'
        r'\S+\s+'
        r'\[(?P<timestamp>[^\]]+)\]\s+'
        r'"(?P<request>[^"]*)"\s+'
        r'(?P<status_code>\d{3}|-)\s+'
        r'(?P<response_bytes>\d+|-)?'
        r'(?:\s+"(?P<referer>[^"]*)"\s+'
        r'"(?P<user_agent>[^"]*)")?$'
    )

    def read(self, source, filename=None):
        dataframe, _ = self.read_with_metadata(source, filename)
        return dataframe

    def read_with_metadata(self, source, filename=None):
        raw_bytes, source_name, source_kind = self._load_source(
            source,
            filename,
        )

        extension = Path(source_name).suffix.lower()

        if extension not in {".log", ".gz"}:
            raise ValueError(
                f"Unsupported log extension: {extension}"
            )

        if extension == ".gz":
            try:
                content_bytes = gzip.decompress(raw_bytes)
            except (gzip.BadGzipFile, EOFError, OSError) as exc:
                raise ValueError(
                    f"Unable to decompress log file: {exc}"
                ) from exc
        else:
            content_bytes = raw_bytes

        content, encoding = self._decode(content_bytes)

        records = []
        parsed_count = 0
        unparsed_count = 0

        for line_number, line in enumerate(content.splitlines(), start=1):
            match = self.LOG_PATTERN.match(line)

            if match:
                fields = match.groupdict()

                records.append({
                    "line_number": line_number,
                    "raw_line": line,
                    "parse_status": "parsed",
                    "client_host": fields["client_host"],
                    "timestamp": fields["timestamp"],
                    "request": fields["request"],
                    "status_code": self._to_int(
                        fields["status_code"]
                    ),
                    "response_bytes": self._to_int(
                        fields["response_bytes"]
                    ),
                    "referer": self._clean_value(fields["referer"]),
                    "user_agent": self._clean_value(fields["user_agent"]),
                })

                parsed_count += 1

            else:
                records.append({
                    "line_number": line_number,
                    "raw_line": line,
                    "parse_status": "unparsed",
                    "client_host": None,
                    "timestamp": None,
                    "request": None,
                    "status_code": None,
                    "response_bytes": None,
                    "referer": None,
                    "user_agent": None,
                })

                unparsed_count += 1

        if not records:
            raise ValueError("The log file contains no records.")

        dataframe = pd.DataFrame(records)

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": "GZIP LOG" if extension == ".gz" else "LOG",
            "encoding": encoding,
            "file_size_bytes": len(raw_bytes),
            "decompressed_size_bytes": len(content_bytes),
            "total_lines": len(records),
            "parsed_lines": parsed_count,
            "unparsed_lines": unparsed_count,
            "parse_success_percentage": round(
                parsed_count / len(records) * 100, 2
            ),
        }

        return dataframe, metadata

    @staticmethod
    def _to_int(value):
        if value in (None, "-", ""):
            return None
        return int(value)

    @staticmethod
    def _clean_value(value):
        if value in (None, "-"):
            return None
        return value

    @staticmethod
    def _decode(raw_bytes):
        for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                return raw_bytes.decode(encoding), encoding
            except UnicodeDecodeError:
                continue

        raise ValueError("Unable to decode the log file.")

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
            or "uploaded_dataset.log"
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
            raise TypeError("Log source must provide bytes or text.")

        return content, str(source_name), "file_upload"