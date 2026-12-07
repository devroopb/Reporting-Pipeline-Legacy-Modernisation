from __future__ import annotations

from typing import Any

import pandas as pd
from pandas.api import types as ptypes


class BoundaryCheckError(ValueError):
    """Raised when a dataset fails a lightweight pipeline boundary contract."""

    def __init__(self, message: str, report: dict[str, Any] | None = None):
        super().__init__(message)
        self.report = report or {}


def check_dataframe_boundary(
    dataframe: pd.DataFrame,
    *,
    stage: str,
    expected_columns: list[str] | None = None,
    expected_row_count: int | None = None,
    key_columns: list[str] | None = None,
    max_key_null_rate: float = 0.05,
    allow_empty: bool = False,
) -> dict[str, Any]:
    """
    Run lightweight structural checks at ingestion or immediately before output.

    This deliberately avoids expensive value-by-value validation. Individual
    bad rows are handled by the dedicated validation stage; boundary checks
    focus on structural contracts and configured key-column null rates.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(dataframe, pd.DataFrame):
        raise BoundaryCheckError(
            f"{stage} boundary check requires a pandas DataFrame."
        )

    row_count, column_count = dataframe.shape

    if column_count == 0:
        errors.append("Dataset contains no columns.")

    if row_count == 0 and not allow_empty:
        errors.append("Dataset contains no records.")

    columns = list(dataframe.columns)
    blank_columns = [
        str(column) for column in columns
        if not isinstance(column, str) or not column.strip()
    ]
    if blank_columns:
        errors.append("Dataset contains blank or non-string column names.")

    duplicated_columns = (
        dataframe.columns[dataframe.columns.duplicated()].astype(str).tolist()
    )
    if duplicated_columns:
        errors.append(
            "Dataset contains duplicate column names: "
            + ", ".join(duplicated_columns[:10])
        )

    missing_expected = [
        column for column in (expected_columns or [])
        if column not in dataframe.columns
    ]
    if missing_expected:
        errors.append(
            "Missing expected output columns: "
            + ", ".join(map(str, missing_expected))
        )

    if expected_row_count is not None and row_count != expected_row_count:
        errors.append(
            f"Row-count mismatch: expected {expected_row_count:,}, "
            f"received {row_count:,}."
        )

    null_rates: dict[str, float] = {}
    dtype_summary: dict[str, str] = {}

    for column in dataframe.columns:
        series = dataframe[column]
        null_rate = float(series.isna().mean()) if row_count else 0.0
        null_rates[str(column)] = round(null_rate, 4)
        dtype_summary[str(column)] = str(series.dtype)

        # A high-null non-key column is reported, not rejected. The pipeline
        # does not infer that every source column is required.
        if null_rate >= 0.75 and row_count:
            warnings.append(
                f"Column '{column}' is at least 75% null "
                f"({null_rate:.1%})."
            )

        if ptypes.is_object_dtype(series) and series.notna().any():
            observed_types = {
                type(value).__name__
                for value in series.dropna().head(500)
            }
            if len(observed_types) > 1:
                warnings.append(
                    f"Column '{column}' contains mixed inferred value types: "
                    + ", ".join(sorted(observed_types))
                    + "."
                )

    for column in key_columns or []:
        if column not in dataframe.columns:
            errors.append(f"Configured key column '{column}' is missing.")
            continue

        null_rate = (
            float(dataframe[column].isna().mean())
            if row_count else 0.0
        )
        null_count = int(dataframe[column].isna().sum())
        # A lone bad row is quarantined by full validation, not treated as
        # a broken dataset-level contract. Boundary failure requires both
        # a rate breach and more than one affected row.
        if null_count > 1 and null_rate > max_key_null_rate:
            errors.append(
                f"Key column '{column}' has a null rate of {null_rate:.1%} "
                f"({null_count:,} null values), above the allowed "
                f"{max_key_null_rate:.1%}."
            )

    report = {
        "stage": stage,
        "status": "failed" if errors else "passed",
        "row_count": int(row_count),
        "column_count": int(column_count),
        "columns": [str(column) for column in columns],
        "dtypes": dtype_summary,
        "null_rates": null_rates,
        "warnings": warnings,
        "errors": errors,
        "warning_count": len(warnings),
        "error_count": len(errors),
        "max_key_null_rate": max_key_null_rate,
    }

    if errors:
        raise BoundaryCheckError(
            f"{stage} boundary check failed: " + " ".join(errors),
            report=report,
        )

    return report
