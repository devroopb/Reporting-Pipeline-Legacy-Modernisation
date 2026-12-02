
import pandas as pd


class DataProfiler:
    """Generic profiler supporting scalar and nested dataset values."""

    def profile(
        self,
        dataframe: pd.DataFrame,
        missing_value_markers: list = None
    ) -> dict:

        if dataframe.empty:
            raise ValueError("Cannot profile an empty dataset.")

        missing_value_markers = missing_value_markers or []
        column_profiles = {}

        for column in dataframe.columns:
            series = dataframe[column].copy()

            if missing_value_markers:
                series = series.map(
                    lambda value: self._replace_marker(
                        value, missing_value_markers
                    )
                )

            non_null = series.dropna()

            unique_count = len({
                self._canonical_value(value)
                for value in non_null
            })

            column_info = {
                "data_type": str(dataframe[column].dtype),
                "total_values": int(len(series)),
                "missing_values": int(series.isna().sum()),
                "missing_percentage": round(
                    float(series.isna().mean() * 100), 2
                ),
                "unique_values": unique_count,
                "sample_values": [
                    str(value)
                    for value in non_null.head(5).tolist()
                ]
            }

            if pd.api.types.is_numeric_dtype(series):
                column_info["statistics"] = {
                    "minimum": self._safe_number(series.min()),
                    "maximum": self._safe_number(series.max()),
                    "mean": self._safe_number(series.mean()),
                    "median": self._safe_number(series.median())
                }

            column_profiles[str(column)] = column_info

        return {
            "record_count": int(len(dataframe)),
            "column_count": int(len(dataframe.columns)),
            "duplicate_rows": self._count_duplicate_rows(dataframe),
            "columns": column_profiles
        }

    @staticmethod
    def _replace_marker(value, markers):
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
        """Convert nested values into hashable representations."""

        if value is None or value is pd.NA:
            return ("missing",)

        if isinstance(value, dict):
            items = [
                (
                    cls._canonical_value(key),
                    cls._canonical_value(item)
                )
                for key, item in value.items()
            ]

            return ("dict", tuple(sorted(items, key=repr)))

        if isinstance(value, (list, tuple)):
            return (
                type(value).__name__,
                tuple(cls._canonical_value(item) for item in value)
            )

        if isinstance(value, set):
            items = [
                cls._canonical_value(item)
                for item in value
            ]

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
    def _count_duplicate_rows(cls, dataframe):
        seen = set()
        duplicate_count = 0

        for row in dataframe.itertuples(index=False, name=None):
            row_key = tuple(
                cls._canonical_value(value)
                for value in row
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
