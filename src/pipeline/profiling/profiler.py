
from typing import Any

import pandas as pd


class DataProfiler:
    """Profile tabular datasets, including columns containing nested values."""

    def profile(
        self,
        dataframe: pd.DataFrame,
        missing_value_markers: list | None = None,
    ) -> dict:
        if dataframe.empty:
            raise ValueError("Cannot profile an empty dataset.")

        markers = missing_value_markers or []
        column_profiles = {}

        for column in dataframe.columns:
            # Avoid copying every column when no additional markers
            # need to be interpreted as missing.
            series = dataframe[column]

            if markers:
                series = self._apply_missing_markers(series, markers)

            missing_count = int(series.isna().sum())
            non_null = series.dropna()

            column_info = {
                "data_type": str(dataframe[column].dtype),
                "total_values": len(series),
                "missing_values": missing_count,
                "missing_percentage": round(
                    missing_count / len(series) * 100,
                    2,
                ),
                "unique_values": self._count_unique_values(non_null),
                "sample_values": [
                    str(value) for value in non_null.head(5)
                ],
            }

            if pd.api.types.is_numeric_dtype(series):
                column_info["statistics"] = {
                    "minimum": self._safe_number(series.min()),
                    "maximum": self._safe_number(series.max()),
                    "mean": self._safe_number(series.mean()),
                    "median": self._safe_number(series.median()),
                }

            column_profiles[str(column)] = column_info

        return {
            "record_count": int(len(dataframe)),
            "column_count": int(len(dataframe.columns)),
            "duplicate_rows": self._count_duplicate_rows(dataframe),
            "columns": column_profiles,
        }

    @classmethod
    def _apply_missing_markers(cls, series: pd.Series, markers: list):
        """Apply additional missing markers using vectorised operations."""

        try:
            marker_mask = series.isin(markers)

            if marker_mask.any():
                return series.mask(marker_mask)

            return series

        except (TypeError, ValueError):
            # Preserve support for nested or unhashable values.
            return series.map(
                lambda value: cls._replace_marker(value, markers)
            )

    @classmethod
    def _count_unique_values(cls, series: pd.Series) -> int:
        """Use Pandas' optimised distinct counting where possible."""

        try:
            return int(series.nunique(dropna=True))

        except (TypeError, ValueError):
            # Fallback for columns containing lists, dictionaries,
            # sets, or other unhashable values.
            return len({
                cls._canonical_value(value)
                for value in series
            })

    @staticmethod
    def _replace_marker(value: Any, markers: list):
        if isinstance(value, (list, tuple, dict, set)):
            return value

        for marker in markers:
            try:
                if bool(value == marker):
                    return pd.NA
            except (TypeError, ValueError):
                continue

        return value

    @classmethod
    def _canonical_value(cls, value):
        """Convert values into hashable representations for comparison."""

        if value is None or value is pd.NA:
            return ("missing",)

        if isinstance(value, dict):
            items = (
                (
                    cls._canonical_value(key),
                    cls._canonical_value(item),
                )
                for key, item in value.items()
            )
            return ("dict", tuple(sorted(items, key=repr)))

        if isinstance(value, (list, tuple)):
            return (
                type(value).__name__,
                tuple(cls._canonical_value(item) for item in value),
            )

        if isinstance(value, set):
            items = (
                cls._canonical_value(item) for item in value
            )
            return ("set", tuple(sorted(items, key=repr)))

        try:
            missing = pd.isna(value)
            if not hasattr(missing, "__len__") and bool(missing):
                return ("missing",)
        except (TypeError, ValueError):
            pass

        try:
            hash(value)
            return (type(value).__name__, value)
        except TypeError:
            return (type(value).__name__, repr(value))

    @classmethod
    def _count_duplicate_rows(cls, dataframe: pd.DataFrame) -> int:
        """Count duplicate rows using Pandas' optimised implementation."""

        try:
            return int(dataframe.duplicated().sum())

        except (TypeError, ValueError):
            # Retain support for dataframes containing nested values.
            seen = set()
            duplicate_count = 0

            for row in dataframe.itertuples(index=False, name=None):
                row_key = tuple(
                    cls._canonical_value(value) for value in row
                )

                if row_key in seen:
                    duplicate_count += 1
                else:
                    seen.add(row_key)

            return duplicate_count

    @staticmethod
    def _safe_number(value):
        if pd.isna(value):
            return None

        return float(value)