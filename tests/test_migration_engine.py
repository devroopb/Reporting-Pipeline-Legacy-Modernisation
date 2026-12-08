
import pandas as pd
import pytest

from src.pipeline.migration.database_connector import SQLiteConnector
from src.pipeline.migration.migration_engine import MigrationEngine


def test_migration_with_successful_and_failed_records(tmp_path):
    database_path = tmp_path / "migration_test.db"

    connector = SQLiteConnector(database_path)
    engine = MigrationEngine()

    dataframe = pd.DataFrame(
        {
            "record_id": [1, 1, 2],
            "name": ["Alice", "Duplicate Alice", "Bob"],
            "age": [28, 30, 35],
        },
        index=[10, 11, 12],
    )

    target_schema = [
        {
            "name": "record_id",
            "type": "integer",
            "primary_key": True,
        },
        {
            "name": "name",
            "type": "string",
            "nullable": False,
        },
        {
            "name": "age",
            "type": "integer",
        },
    ]

    result = engine.migrate(
        dataframe=dataframe,
        connector=connector,
        table_name="test_records",
        target_schema=target_schema,
    )

    assert result.status == "completed_with_errors"
    assert result.source_record_count == 3
    assert result.attempted_records == 3
    assert result.migrated_records == 2
    assert result.failed_records == 1

    assert result.metadata["record_accounting_passed"] is True
    assert result.metadata["destination_record_count"] == 2

    assert len(result.errors) == 1
    assert result.errors[0]["row_index"] == 11

    connection = connector.connect()

    try:
        records = connection.execute(
            """
            SELECT record_id, name, age
            FROM test_records
            ORDER BY record_id
            """
        ).fetchall()

        assert records == [
            (1, "Alice", 28),
            (2, "Bob", 35),
        ]

    finally:
        connection.close()


def test_empty_dataframe_does_not_create_database_table(tmp_path):
    database_path = tmp_path / "empty_test.db"

    connector = SQLiteConnector(database_path)
    engine = MigrationEngine()

    dataframe = pd.DataFrame(
        columns=["record_id", "name"]
    )

    result = engine.migrate(
        dataframe=dataframe,
        connector=connector,
        table_name="empty_records",
    )

    assert result.status == "completed"
    assert result.source_record_count == 0
    assert result.migrated_records == 0
    assert result.failed_records == 0


def test_invalid_table_name_fails_safely(tmp_path):
    connector = SQLiteConnector(
        tmp_path / "invalid_name_test.db"
    )

    engine = MigrationEngine()

    dataframe = pd.DataFrame({
        "record_id": [1],
        "name": ["Alice"],
    })

    result = engine.migrate(
        dataframe=dataframe,
        connector=connector,
        table_name="records; DROP TABLE users",
    )

    assert result.status == "failed"
    assert result.migrated_records == 0
    assert result.error_message is not None


def test_missing_destination_column_rolls_back(tmp_path):
    connector = SQLiteConnector(
        tmp_path / "schema_test.db"
    )

    engine = MigrationEngine()

    # Create an existing destination table with an incompatible schema.
    connection = connector.connect()

    try:
        connection.execute(
            """
            CREATE TABLE existing_records (
                record_id INTEGER PRIMARY KEY
            )
            """
        )
        connection.commit()
    finally:
        connection.close()

    dataframe = pd.DataFrame({
        "record_id": [1],
        "name": ["Alice"],
    })

    result = engine.migrate(
        dataframe=dataframe,
        connector=connector,
        table_name="existing_records",
    )

    assert result.status == "failed"
    assert result.migrated_records == 0
    assert result.metadata["transaction_rolled_back"] is True
