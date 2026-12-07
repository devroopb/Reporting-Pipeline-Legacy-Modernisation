import pandas as pd
import pytest

from src.pipeline.core.boundary_checks import (
    BoundaryCheckError,
    check_dataframe_boundary,
)


def test_ingestion_boundary_passes_valid_structure():
    dataframe = pd.DataFrame({
        "record_id": [1, 2, 3],
        "amount": [10.0, 20.0, 30.0],
    })

    report = check_dataframe_boundary(
        dataframe,
        stage="ingestion",
    )

    assert report["status"] == "passed"
    assert report["row_count"] == 3
    assert report["column_count"] == 2
    assert report["error_count"] == 0


def test_ingestion_boundary_rejects_empty_dataset():
    with pytest.raises(BoundaryCheckError, match="no records"):
        check_dataframe_boundary(
            pd.DataFrame(columns=["record_id"]),
            stage="ingestion",
        )


def test_boundary_warns_on_high_null_rate_without_failing_non_key_column():
    dataframe = pd.DataFrame({
        "record_id": [1, 2, 3, 4],
        "legacy_note": [None, None, None, "note"],
    })

    report = check_dataframe_boundary(
        dataframe,
        stage="ingestion",
    )

    assert report["status"] == "passed"
    assert any("legacy_note" in warning for warning in report["warnings"])


def test_final_boundary_checks_required_key_null_rate():
    dataframe = pd.DataFrame({
        "record_id": [1, None, None, None],
        "amount": [10.0, 20.0, 30.0, 40.0],
    })

    with pytest.raises(BoundaryCheckError, match="null rate"):
        check_dataframe_boundary(
            dataframe,
            stage="final_output",
            expected_columns=["record_id", "amount"],
            key_columns=["record_id"],
            max_key_null_rate=0.05,
        )


def test_final_boundary_detects_row_count_and_missing_column_contracts():
    dataframe = pd.DataFrame({"record_id": [1, 2]})

    with pytest.raises(BoundaryCheckError) as error:
        check_dataframe_boundary(
            dataframe,
            stage="final_output",
            expected_columns=["record_id", "amount"],
            expected_row_count=3,
            allow_empty=True,
        )

    assert "Missing expected output columns" in str(error.value)
    assert "Row-count mismatch" in str(error.value)



def test_single_missing_key_value_does_not_fail_boundary():
    dataframe = pd.DataFrame({
        "record_id": [1, None, 3, 4, 5],
        "amount": [10, 20, 30, 40, 50],
    })

    report = check_dataframe_boundary(
        dataframe,
        stage="final_output",
        key_columns=["record_id"],
        max_key_null_rate=0.05,
    )

    assert report["status"] == "passed"
