
from __future__ import annotations

from typing import Any

import pandas as pd

from src.pipeline.migration.database_connector import (
    DatabaseConnector,
)
from src.pipeline.migration.migration_result import (
    MigrationResult,
)


class MigrationEngine:
    """
    Executes deterministic, database-agnostic migrations.

    Records are inserted in batches for performance. If a batch fails,
    it is rolled back and retried record by record so individual failures
    can be identified without losing valid records.
    """

    def __init__(self, batch_size: int = 500):
        if not isinstance(batch_size, int) or batch_size < 1:
            raise ValueError("Batch size must be a positive integer.")

        self.batch_size = batch_size

    @staticmethod
    def _execute_control(connection, sql: str) -> None:
        """Execute transaction-control SQL using a DB-API cursor."""

        cursor = connection.cursor()

        try:
            cursor.execute(sql)
        finally:
            try:
                cursor.close()
            except Exception:
                pass

    @staticmethod
    def _savepoint(connection, connector, name: str) -> None:
        """Create a savepoint using dialect-specific syntax."""

        dialect = connector.dialect

        if dialect == "sqlserver":
            sql = f"SAVE TRANSACTION {name}"
        else:
            sql = f"SAVEPOINT {name}"

        MigrationEngine._execute_control(connection, sql)

    @staticmethod
    def _rollback_savepoint(connection, connector, name: str) -> None:
        """Roll back to a savepoint using dialect-specific syntax."""

        dialect = connector.dialect

        if dialect == "sqlserver":
            sql = f"ROLLBACK TRANSACTION {name}"
        elif dialect == "oracle":
            sql = f"ROLLBACK TO {name}"
        else:
            sql = f"ROLLBACK TO SAVEPOINT {name}"

        MigrationEngine._execute_control(connection, sql)

    @staticmethod
    def _release_savepoint(connection, connector, name: str) -> None:
        """
        Release a savepoint where supported.

        SQL Server and Oracle do not support RELEASE SAVEPOINT.
        """

        if connector.dialect in ("sqlserver", "oracle"):
            return

        MigrationEngine._execute_control(
            connection,
            f"RELEASE SAVEPOINT {name}",
        )

    @staticmethod
    def _build_insert_statement(
        connector: DatabaseConnector,
        table_name: str,
        columns: list[str],
    ) -> str:
        """Build a parameterised INSERT statement."""

        table = connector.quote_identifier(table_name)

        quoted_columns = [
            connector.quote_identifier(str(column))
            for column in columns
        ]

        placeholders = ", ".join(
            connector._placeholder(index + 1)
            for index in range(len(columns))
        )

        return (
            f"INSERT INTO {table} "
            f"({', '.join(quoted_columns)}) "
            f"VALUES ({placeholders})"
        )

    @staticmethod
    def _convert_record(
        connector: DatabaseConnector,
        record: dict[str, Any],
        columns: list[str],
    ) -> tuple:
        """Convert a record into database-compatible values."""

        return tuple(
            connector._convert_value(record[column])
            for column in columns
        )

    def _insert_batch(
        self,
        connection,
        connector: DatabaseConnector,
        statement: str,
        records: list[tuple],
    ) -> None:
        """Insert a batch using the database driver's executemany."""

        cursor = connection.cursor()

        try:
            cursor.executemany(statement, records)
        finally:
            try:
                cursor.close()
            except Exception:
                pass

    def _migrate_individually(
        self,
        connection,
        connector: DatabaseConnector,
        statement: str,
        batch: list[tuple],
        result: MigrationResult,
        batch_number: int,
    ) -> None:
        """
        Retry a failed batch record by record.

        Each record receives its own savepoint, allowing an individual
        failure to be isolated without aborting the remaining records.
        """

        cursor = connection.cursor()

        try:
            for position, (row_index, values) in enumerate(batch):
                savepoint = (
                    f"migration_{batch_number}_record_{position}"
                )

                try:
                    self._savepoint(
                        connection,
                        connector,
                        savepoint,
                    )

                    cursor.execute(statement, values)

                    self._release_savepoint(
                        connection,
                        connector,
                        savepoint,
                    )

                    result.migrated_records += 1

                except Exception as record_error:
                    try:
                        self._rollback_savepoint(
                            connection,
                            connector,
                            savepoint,
                        )

                        self._release_savepoint(
                            connection,
                            connector,
                            savepoint,
                        )

                    except Exception as rollback_error:
                        raise RuntimeError(
                            "Unable to roll back a failed record. "
                            "The migration transaction cannot safely "
                            "continue."
                        ) from rollback_error

                    result.failed_records += 1

                    result.add_error(
                        row_index=row_index,
                        message=str(record_error),
                    )

        finally:
            try:
                cursor.close()
            except Exception:
                pass

    def migrate(
        self,
        dataframe: pd.DataFrame,
        connector: DatabaseConnector,
        table_name: str,
        target_schema: Any = None,
        destination_name: str | None = None,
    ) -> MigrationResult:
        """
        Migrate a validated DataFrame into a destination table.

        Failed batches are retried individually. Transaction-level
        failures roll back the migration.
        """

        result = MigrationResult(
            destination_type=type(connector).__name__,
            destination_name=(
                destination_name
                or getattr(connector, "database_path", None)
                or type(connector).__name__
            ),
            destination_table=table_name,
        )

        if not isinstance(dataframe, pd.DataFrame):
            result.fail(
                "Migration input must be a pandas DataFrame."
            )
            return result

        result.source_record_count = len(dataframe)

        if dataframe.columns.duplicated().any():
            result.fail(
                "Migration input contains duplicate column names."
            )
            return result

        if len(dataframe.columns) == 0:
            result.fail(
                "Migration input contains no columns."
            )
            return result

        if dataframe.empty:
            result.complete()
            result.metadata["message"] = (
                "No validated records were available to migrate."
            )
            return result

        connection = None

        try:
            connection = connector.connect()

            connector.create_table(
                connection=connection,
                table_name=table_name,
                target_schema=target_schema,
                dataframe_columns=list(dataframe.columns),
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
                    "The destination table is missing source columns: "
                    + ", ".join(map(str, missing_columns))
                )

            columns = list(dataframe.columns)

            statement = self._build_insert_statement(
                connector,
                table_name,
                columns,
            )

            result.metadata["destination_columns"] = (
                destination_columns
            )
            result.metadata["source_columns"] = columns
            result.metadata["batch_size"] = self.batch_size
            result.metadata["batch_count"] = (
                (len(dataframe) + self.batch_size - 1)
                // self.batch_size
            )
            result.metadata["failed_batches"] = 0
            result.metadata["individual_retries"] = 0

            # Preserve original DataFrame indices for error reporting.
            records = [
                (
                    row_index,
                    self._convert_record(
                        connector,
                        row.to_dict(),
                        columns,
                    ),
                )
                for row_index, row in dataframe.iterrows()
            ]

            for batch_number, start in enumerate(
                range(0, len(records), self.batch_size)
            ):
                batch = records[
                    start:start + self.batch_size
                ]

                savepoint = f"migration_batch_{batch_number}"

                # Count each source record only once, even if its
                # batch needs to be retried individually.
                result.attempted_records += len(batch)

                try:
                    self._savepoint(
                        connection,
                        connector,
                        savepoint,
                    )

                    self._insert_batch(
                        connection,
                        connector,
                        statement,
                        [values for _, values in batch],
                    )

                    self._release_savepoint(
                        connection,
                        connector,
                        savepoint,
                    )

                    result.migrated_records += len(batch)

                except Exception:
                    try:
                        self._rollback_savepoint(
                            connection,
                            connector,
                            savepoint,
                        )

                        self._release_savepoint(
                            connection,
                            connector,
                            savepoint,
                        )

                    except Exception as rollback_error:
                        raise RuntimeError(
                            "Unable to roll back a failed batch. "
                            "The migration transaction cannot safely "
                            "continue."
                        ) from rollback_error

                    result.metadata["failed_batches"] += 1
                    result.metadata["individual_retries"] += len(batch)

                    self._migrate_individually(
                        connection=connection,
                        connector=connector,
                        statement=statement,
                        batch=batch,
                        result=result,
                        batch_number=batch_number,
                    )

            # Read the count before committing so a count failure
            # can still cause the migration transaction to roll back.
            result.metadata["destination_record_count"] = (
                connector.get_record_count(
                    connection,
                    table_name,
                )
            )

            result.metadata["record_accounting_passed"] = (
                result.source_record_count
                == (
                    result.migrated_records
                    + result.failed_records
                    + result.skipped_records
                )
            )

            if not result.metadata["record_accounting_passed"]:
                raise RuntimeError(
                    "Migration record counts do not reconcile."
                )

            connection.commit()

            result.complete()

        except Exception as error:
            if connection is not None:
                try:
                    connection.rollback()
                except Exception:
                    pass

            result.fail(str(error))

            # A transaction-level failure invalidates every insert
            # in this transaction, including previously successful ones.
            result.migrated_records = 0
            result.failed_records = result.source_record_count
            result.errors = []

            result.metadata["transaction_rolled_back"] = True
            result.metadata["record_accounting_passed"] = True

        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception:
                    pass

        return result