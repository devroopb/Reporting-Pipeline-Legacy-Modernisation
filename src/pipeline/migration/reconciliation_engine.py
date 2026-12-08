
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
    """
    Verify accepted source records against destination records.

    SQLite reconciliation uses temporary staging tables and
    database-side multiset comparison to avoid loading the
    entire destination dataset into Python.

    Other connectors use a chunked DB-API fallback.
    """

    def __init__(
        self,
        batch_size: int = 5000,
        detail_limit: int = 1000,
    ):
        if not isinstance(batch_size, int) or batch_size < 1:
            raise ValueError("Batch size must be a positive integer.")

        if not isinstance(detail_limit, int) or detail_limit < 1:
            raise ValueError("Detail limit must be a positive integer.")

        self.batch_size = batch_size
        self.detail_limit = detail_limit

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

    @staticmethod
    def _base_result(dataframe: pd.DataFrame) -> dict[str, Any]:
        return {
            "status": "failed",
            "passed": False,
            "source_record_count": len(dataframe),
            "destination_record_count": 0,
            "matched_record_count": 0,
            "missing_record_count": 0,
            "missing_records": [],
            "missing_records_truncated": False,
            "error": None,
        }

    @staticmethod
    def _validate_input(
        dataframe: pd.DataFrame,
        connector: DatabaseConnector,
        connection,
        table_name: str,
    ) -> list[str]:
        """Validate the source and destination schema."""

        if not connector.table_exists(connection, table_name):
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

        return list(dataframe.columns)

    def _reconcile_sqlite(
        self,
        dataframe: pd.DataFrame,
        connector: DatabaseConnector,
        connection,
        table_name: str,
        result: dict[str, Any],
    ) -> None:
        """
        Reconcile using SQLite temporary staging and grouped SQL.

        Both source and destination records are grouped by their
        complete column values. This preserves duplicate counts.
        """

        columns = list(dataframe.columns)

        quoted_table = connector.quote_identifier(table_name)

        quoted_columns = [
            connector.quote_identifier(str(column))
            for column in columns
        ]

        staging_name = "__reconciliation_source"

        quoted_staging = connector.quote_identifier(staging_name)

        # Recreate the temporary staging table using the destination
        # table's column definitions and SQLite type affinities.
        connection.execute(
            f"DROP TABLE IF EXISTS temp.{quoted_staging}"
        )

        connection.execute(
            f"""
            CREATE TEMP TABLE {quoted_staging} AS
            SELECT {', '.join(quoted_columns)}
            FROM {quoted_table}
            WHERE 0
            """
        )

        placeholders = ", ".join(
            connector._placeholder(index + 1)
            for index in range(len(columns))
        )

        insert_sql = (
            f"INSERT INTO {quoted_staging} "
            f"({', '.join(quoted_columns)}) "
            f"VALUES ({placeholders})"
        )

        # Populate the staging table in bounded batches.
        # The full source is never converted into a separate list.
        cursor = connection.cursor()

        try:
            for start in range(
                0,
                len(dataframe),
                self.batch_size,
            ):
                batch_frame = dataframe.iloc[
                    start:start + self.batch_size
                ]

                batch = [
                    tuple(
                        connector._convert_value(value)
                        for value in row
                    )
                    for row in batch_frame.itertuples(
                        index=False,
                        name=None,
                    )
                ]

                cursor.executemany(insert_sql, batch)

        finally:
            cursor.close()

        result["destination_record_count"] = int(
            connection.execute(
                f"SELECT COUNT(*) FROM {quoted_table}"
            ).fetchone()[0]
        )

        # Group both datasets and compare duplicate frequencies.
        #
        # SQLite's IS operator provides null-safe equality:
        # NULL IS NULL evaluates to true.
        source_groups = (
            f"""
            SELECT {', '.join(quoted_columns)},
                   COUNT(*) AS expected_count
            FROM {quoted_staging}
            GROUP BY {', '.join(quoted_columns)}
            """
        )

        destination_groups = (
            f"""
            SELECT {', '.join(quoted_columns)},
                   COUNT(*) AS actual_count
            FROM {quoted_table}
            GROUP BY {', '.join(quoted_columns)}
            """
        )

        join_conditions = " AND ".join(
            f"s.{column} IS d.{column}"
            for column in quoted_columns
        )

        differences = f"""
            WITH source_counts AS (
                {source_groups}
            ),
            destination_counts AS (
                {destination_groups}
            ),
            differences AS (
                SELECT
                    s.expected_count,
                    COALESCE(d.actual_count, 0) AS actual_count,
                    CASE
                        WHEN s.expected_count > COALESCE(d.actual_count, 0)
                        THEN s.expected_count - COALESCE(d.actual_count, 0)
                        ELSE 0
                    END AS missing_count
                FROM source_counts s
                LEFT JOIN destination_counts d
                    ON {join_conditions}
            )
        """

        total_missing_sql = (
            differences
            + """
            SELECT COALESCE(SUM(missing_count), 0)
            FROM differences
            """
        )

        total_missing = int(
            connection.execute(total_missing_sql).fetchone()[0]
        )

        result["missing_record_count"] = total_missing

        result["matched_record_count"] = (
            result["source_record_count"] - total_missing
        )

        # Return a bounded sample of missing record groups.
        # The total missing count above remains exact.
        source_select_columns = ", ".join(
            f"s.{column}"
            for column in quoted_columns
        )

        details_sql = (
            f"""
            WITH source_counts AS (
                {source_groups}
            ),
            destination_counts AS (
                {destination_groups}
            ),
            differences AS (
                SELECT
                    {source_select_columns},
                    s.expected_count,
                    COALESCE(d.actual_count, 0) AS actual_count,
                    CASE
                        WHEN s.expected_count > COALESCE(d.actual_count, 0)
                        THEN s.expected_count - COALESCE(d.actual_count, 0)
                        ELSE 0
                    END AS missing_count
                FROM source_counts s
                LEFT JOIN destination_counts d
                    ON {join_conditions}
            )
            SELECT *
            FROM differences
            WHERE missing_count > 0
            LIMIT ?
            """
        )

        detail_rows = connection.execute(
            details_sql,
            (self.detail_limit,),
        ).fetchall()

        result["missing_records"] = [
            {
                "record": list(row[:len(columns)]),
                "expected_count": int(row[len(columns)]),
                "actual_count": int(row[len(columns) + 1]),
                "missing_count": int(row[len(columns) + 2]),
            }
            for row in detail_rows
        ]

        result["missing_records_truncated"] = (
            total_missing > sum(
                item["missing_count"]
                for item in result["missing_records"]
            )
        )

        connection.execute(
            f"DROP TABLE IF EXISTS temp.{quoted_staging}"
        )

    def _reconcile_generic(
        self,
        dataframe: pd.DataFrame,
        connector: DatabaseConnector,
        connection,
        table_name: str,
        result: dict[str, Any],
    ) -> None:
        """
        Generic fallback for non-SQLite database connectors.

        Fetches destination records incrementally rather than
        calling fetchall().
        """

        columns = list(dataframe.columns)

        quoted_table = connector.quote_identifier(table_name)

        quoted_columns = [
            connector.quote_identifier(str(column))
            for column in columns
        ]

        sql = (
            f"SELECT {', '.join(quoted_columns)} "
            f"FROM {quoted_table}"
        )

        source_records = Counter(
            self._record_key(row)
            for row in dataframe.itertuples(
                index=False,
                name=None,
            )
        )

        destination_records = Counter()

        cursor = connection.cursor()

        try:
            cursor.execute(sql)

            while True:
                rows = cursor.fetchmany(self.batch_size)

                if not rows:
                    break

                destination_records.update(
                    self._record_key(row)
                    for row in rows
                )

        finally:
            try:
                cursor.close()
            except Exception:
                pass

        result["destination_record_count"] = sum(
            destination_records.values()
        )

        missing_records = []
        total_missing = 0
        reported_missing = 0

        for record, expected_count in source_records.items():
            actual_count = destination_records.get(record, 0)

            missing_count = max(
                expected_count - actual_count,
                0,
            )

            if missing_count:
                total_missing += missing_count

                if reported_missing < self.detail_limit:
                    reported_count = min(
                        missing_count,
                        self.detail_limit - reported_missing,
                    )

                    missing_records.append({
                        "record": list(record),
                        "expected_count": expected_count,
                        "actual_count": actual_count,
                        "missing_count": missing_count,
                    })

                    reported_missing += reported_count

        result["missing_records"] = missing_records
        result["missing_record_count"] = total_missing

        result["matched_record_count"] = (
            result["source_record_count"] - total_missing
        )

        result["missing_records_truncated"] = (
            total_missing > reported_missing
        )

    def reconcile(
        self,
        dataframe: pd.DataFrame,
        connector: DatabaseConnector,
        table_name: str,
    ) -> dict[str, Any]:
        """
        Compare accepted source records with destination records.

        Duplicate-aware multiset comparison is used for both paths.
        """

        if not isinstance(dataframe, pd.DataFrame):
            return {
                "status": "failed",
                "passed": False,
                "source_record_count": 0,
                "destination_record_count": 0,
                "matched_record_count": 0,
                "missing_record_count": 0,
                "missing_records": [],
                "missing_records_truncated": False,
                "error": (
                    "Reconciliation input must be a pandas DataFrame."
                ),
            }

        result = self._base_result(dataframe)

        if dataframe.columns.duplicated().any():
            result["error"] = (
                "Reconciliation input contains duplicate columns."
            )
            return result

        if dataframe.empty:
            result["status"] = "passed"
            result["passed"] = True
            result["message"] = (
                "No accepted records were available to reconcile."
            )
            return result

        if len(dataframe.columns) == 0:
            result["error"] = (
                "Reconciliation input contains no columns."
            )
            return result

        connection = None

        try:
            connection = connector.connect()

            self._validate_input(
                dataframe=dataframe,
                connector=connector,
                connection=connection,
                table_name=table_name,
            )

            if connector.dialect == "sqlite":
                self._reconcile_sqlite(
                    dataframe=dataframe,
                    connector=connector,
                    connection=connection,
                    table_name=table_name,
                    result=result,
                )
            else:
                self._reconcile_generic(
                    dataframe=dataframe,
                    connector=connector,
                    connection=connection,
                    table_name=table_name,
                    result=result,
                )

            result["passed"] = (
                result["missing_record_count"] == 0
                and (
                    result["source_record_count"]
                    == result["matched_record_count"]
                )
            )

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