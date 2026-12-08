
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import pandas as pd


def utc_timestamp() -> str:
    """Return the current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class MigrationResult:
    """Standardised result returned by a database migration."""

    migration_id: str = field(
        default_factory=lambda: str(uuid4())
    )

    status: str = "pending"

    destination_type: str | None = None
    destination_name: str | None = None
    destination_table: str | None = None

    started_at: str = field(default_factory=utc_timestamp)
    completed_at: str | None = None

    source_record_count: int = 0
    attempted_records: int = 0
    migrated_records: int = 0
    failed_records: int = 0
    skipped_records: int = 0

    error_message: str | None = None

    errors: list[dict[str, Any]] = field(
        default_factory=list
    )

    reconciliation: dict[str, Any] = field(
        default_factory=dict
    )

    metadata: dict[str, Any] = field(
        default_factory=dict
    )

    def complete(self) -> None:
        """Mark migration execution as complete."""
        self.completed_at = utc_timestamp()

        if self.failed_records > 0:
            self.status = (
                "completed_with_errors"
                if self.migrated_records > 0
                else "failed"
            )
        else:
            self.status = "completed"

    def fail(self, message: str) -> None:
        """Record a migration-level failure."""
        self.status = "failed"
        self.error_message = message
        self.completed_at = utc_timestamp()

    def add_error(
        self,
        row_index: Any,
        message: str,
        field: str | None = None,
    ) -> None:
        """Record a failed record without discarding its identity."""
        self.errors.append({
            "row_index": row_index,
            "field": field,
            "error": message,
        })

    def to_dict(self) -> dict[str, Any]:
        """Return a serialisable representation of the result."""
        result = asdict(self)

        result["errors"] = [
            {
                **error,
                "row_index": (
                    error["row_index"].item()
                    if hasattr(error["row_index"], "item")
                    else error["row_index"]
                ),
            }
            for error in self.errors
        ]

        return result

    def errors_dataframe(self) -> pd.DataFrame:
        """Return migration errors as a DataFrame."""
        columns = [
            "row_index",
            "field",
            "error",
        ]

        return pd.DataFrame(
            self.errors,
            columns=columns,
        )
