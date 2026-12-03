import gzip
import re
from pathlib import Path

import pandas as pd


class LogConnector:
    """Read Apache/NASA-style HTTP access logs."""

    LOG_PATTERN = re.compile(
        r'^(?P<client_host>\S+)\s+\S+\s+\S+\s+'
        r'\[(?P<timestamp>[^\]]+)\]\s+'
        r'"(?P<request>[^"]*)"\s+'
        r'(?P<status_code>\d{3}|-)\s+'
        r'(?P<response_bytes>\d+|-)?'
        r'(?:\s+"(?P<referer>[^"]*)"\s+'
        r'"(?P<user_agent>[^"]*)")?$'
    )

    def read(self, source, filename=None):
        return self.read_with_metadata(source, filename)[0]

    def read_with_metadata(self, source, filename=None):
        raw, name, kind = self._load_source(source, filename)
        extension = Path(name).suffix.lower()

        if extension not in {".log", ".gz"}:
            raise ValueError(f"Unsupported log extension: {extension}")

        try:
            content_bytes = gzip.decompress(raw) if extension == ".gz" else raw
        except (gzip.BadGzipFile, EOFError, OSError) as exc:
            raise ValueError(f"Unable to decompress log file: {exc}") from exc

        content, encoding = self._decode(content_bytes)
        records, parsed = [], 0

        for number, line in enumerate(content.splitlines(), 1):
            match = self.LOG_PATTERN.match(line)
            fields = match.groupdict() if match else {}
            is_parsed = bool(match)

            records.append({
                "line_number": number,
                "raw_line": line,
                "parse_status": "parsed" if is_parsed else "unparsed",
                "client_host": fields.get("client_host"),
                "timestamp": fields.get("timestamp"),
                "request": fields.get("request"),
                "status_code": self._to_int(fields.get("status_code")),
                "response_bytes": self._to_int(fields.get("response_bytes")),
                "referer": self._clean_value(fields.get("referer")),
                "user_agent": self._clean_value(fields.get("user_agent")),
            })
            parsed += is_parsed

        if not records:
            raise ValueError("The log file contains no records.")

        total = len(records)
        return pd.DataFrame(records), {
            "source_name": name,
            "source_kind": kind,
            "source_format": "GZIP LOG" if extension == ".gz" else "LOG",
            "encoding": encoding,
            "file_size_bytes": len(raw),
            "decompressed_size_bytes": len(content_bytes),
            "total_lines": total,
            "parsed_lines": parsed,
            "unparsed_lines": total - parsed,
            "parse_success_percentage": round(parsed / total * 100, 2),
        }

    @staticmethod
    def _to_int(value):
        return int(value) if value not in (None, "-", "") else None

    @staticmethod
    def _clean_value(value):
        return None if value in (None, "-") else value

    @staticmethod
    def _decode(raw_bytes):
        for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                return raw_bytes.decode(encoding), encoding
            except UnicodeDecodeError:
                continue
        raise ValueError("Unable to decode the log file.")

    @staticmethod
    def _load_source(source, filename=None):
        if isinstance(source, (str, Path)):
            path = Path(source)
            if not path.is_file():
                raise FileNotFoundError(f"File not found: {path}")
            return path.read_bytes(), path.name, "filesystem"

        name = filename or getattr(source, "name", None) or "uploaded_dataset.log"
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
            raise TypeError("Log source must provide bytes or text.")
        return content, str(name), "file_upload"