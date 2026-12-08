
import pandas as pd

from src.pipeline.migration.database_connector import SQLiteConnector
from src.pipeline.migration.migration_engine import MigrationEngine
from src.pipeline.migration.reconciliation_engine import (
    ReconciliationEngine,
)


def test_reconciliation_passes_after_successful_migration(tmp_path):
    connector = SQLiteConnector(
        tmp_path / "reconciliation.db"
    )

    dataframe = pd.DataFrame({
        "record_id": [1, 2, 3],
        "name": ["Alice", "Bob", "Charlie"],
    })

    migration = MigrationEngine().migrate(
        dataframe=dataframe,
        connector=connector,
        table_name="records",
    )

    assert migration.migrated_records == 3

    result = ReconciliationEngine().reconcile(
        dataframe=dataframe,
        connector=connector,
        table_name="records",
    )

    assert result["passed"] is True
    assert result["source_record_count"] == 3
    assert result["matched_record_count"] == 3
    assert result["missing_record_count"] == 0


def test_reconciliation_detects_missing_records(tmp_path):
    connector = SQLiteConnector(
        tmp_path / "missing_records.db"
    )

    dataframe = pd.DataFrame({
        "record_id": [1, 2, 3],
        "name": ["Alice", "Bob", "Charlie"],
    })

    MigrationEngine().migrate(
        dataframe=dataframe.iloc[:2],
        connector=connector,
        table_name="records",
    )

    result = ReconciliationEngine().reconcile(
        dataframe=dataframe,
        connector=connector,
        table_name="records",
    )

    assert result["passed"] is False
    assert result["matched_record_count"] == 2
    assert result["missing_record_count"] == 1


def test_reconciliation_accounts_for_duplicate_records(tmp_path):
    connector = SQLiteConnector(
        tmp_path / "duplicates.db"
    )

    dataframe = pd.DataFrame({
        "record_id": [1, 1, 2],
        "name": ["Alice", "Alice", "Bob"],
    })

    MigrationEngine().migrate(
        dataframe=dataframe,
        connector=connector,
        table_name="records",
    )

    result = ReconciliationEngine().reconcile(
        dataframe=dataframe,
        connector=connector,
        table_name="records",
    )

    assert result["passed"] is True
    assert result["source_record_count"] == 3
    assert result["matched_record_count"] == 3


def test_reconciliation_fails_if_destination_table_missing(tmp_path):
    connector = SQLiteConnector(
        tmp_path / "missing_table.db"
    )

    dataframe = pd.DataFrame({
        "record_id": [1],
    })

    result = ReconciliationEngine().reconcile(
        dataframe=dataframe,
        connector=connector,
        table_name="records",
    )

    assert result["passed"] is False
    assert result["status"] == "failed"
    assert result["error"] is not None
