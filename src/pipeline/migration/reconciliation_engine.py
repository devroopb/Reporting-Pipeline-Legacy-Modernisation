
from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pandas as pd

from src.pipeline.migration.database_connector import (
    DatabaseConnector,
)


class ReconciliationEngine:
    """Verify accepted source records against destination records."""

    @staticmethod
    def _normalise_value(value: Any) -> Any:
        """Normalise values for comparison across database types."""

        if value is None:
            return None

        if isinstance(value, (dict, list, tuple)):
            return json.dumps(
                value,
                default=str,
                ensure_ascii=False,
                sort_keys=True,
            )

        if isinstance(value, (datetime, date, pd.Timestamp)):
            return value.isoformat()

        if isinstance(value, pd.Timedelta):
            return str(value)

        if isinstance(value, Decimal):
            return str(value)

        try:
            missing = pd.isna(value)

            if isinstance(missing, bool) and missing:
                return None

            if hasattr(missing, "item") and missing.item():
                return None

        except (TypeError, ValueError):
            pass

        if hasattr(value, "item"):
            try:
                value = value.item()
            except (ValueError, TypeError):
                pass

        if isinstance(value, bool):
            return str(int(value))

        # SQLite TEXT columns convert numeric values to strings.
        # Normalising both source and destination values to strings
        # prevents false mismatches caused by SQLite type affinity.
        if isinstance(value, (str, int, float)):
            return str(value)

        if isinstance(value, bytes):
            return value

        return str(value)

    @classmethod
    def _record_key(cls, values: Any) -> tuple:
        return tuple(
            cls._normalise_value(value)
            for value in values
        )

    def reconcile(
        self,
        dataframe: pd.DataFrame,
        connector: DatabaseConnector,
        table_name: str,
    ) -> dict[str, Any]:
        """
        Compare accepted source records with destination records.

        Multiset comparison ensures duplicate records are counted
        individually rather than collapsed into a single match.
        """

        result = {
            "status": "failed",
            "passed": False,
            "source_record_count": 0,
            "destination_record_count": 0,
            "matched_record_count": 0,
            "missing_record_count": 0,
            "missing_records": [],
            "error": None,
        }

        if not isinstance(dataframe, pd.DataFrame):
            result["error"] = (
                "Reconciliation input must be a pandas DataFrame."
            )
            return result

        if dataframe.columns.duplicated().any():
            result["error"] = (
                "Reconciliation input contains duplicate columns."
            )
            return result

        result["source_record_count"] = len(dataframe)

        if dataframe.empty:
            result["status"] = "passed"
            result["passed"] = True
            result["message"] = (
                "No accepted records were available to reconcile."
            )
            return result

        connection = None

        try:
            connection = connector.connect()

            if not connector.table_exists(
                connection,
                table_name,
            ):
                raise ValueError(
                    f"Destination table '{table_name}' does not exist."
                )

            destination_columns = connector.get_table_columns(
                connection,
                table_name,
            )

            missing_columns = [
                column
                for column in dataframe.columns
                if column not in destination_columns
            ]

            if missing_columns:
                raise ValueError(
                    "Destination table is missing columns: "
                    + ", ".join(map(str, missing_columns))
                )

            quoted_table = connector.quote_identifier(table_name)

            quoted_columns = [
                connector.quote_identifier(str(column))
                for column in dataframe.columns
            ]

            sql = (
                f"SELECT {', '.join(quoted_columns)} "
                f"FROM {quoted_table}"
            )

            destination_rows = connection.execute(sql).fetchall()

            result["destination_record_count"] = len(
                destination_rows
            )

            source_records = Counter(
                self._record_key(row)
                for row in dataframe.itertuples(
                    index=False,
                    name=None,
                )
            )

            destination_records = Counter(
                self._record_key(row)
                for row in destination_rows
            )

            missing_records = []

            for record, expected_count in source_records.items():
                actual_count = destination_records.get(record, 0)

                missing_count = max(
                    expected_count - actual_count,
                    0,
                )

                if missing_count:
                    missing_records.append({
                        "record": list(record),
                        "expected_count": expected_count,
                        "actual_count": actual_count,
                        "missing_count": missing_count,
                    })

            total_missing = sum(
                item["missing_count"]
                for item in missing_records
            )

            result["missing_records"] = missing_records
            result["missing_record_count"] = total_missing

            result["matched_record_count"] = (
                result["source_record_count"] - total_missing
            )

            result["passed"] = total_missing == 0
            result["status"] = (
                "passed" if result["passed"] else "failed"
            )

            result["message"] = (
                "All accepted source records were found in the destination."
                if result["passed"]
                else "Some accepted source records were not found "
                     "in the destination."
            )

        except Exception as error:
            result["error"] = str(error)
            result["status"] = "failed"
            result["passed"] = False

        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception:
                    pass

        return result