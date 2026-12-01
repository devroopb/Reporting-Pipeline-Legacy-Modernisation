
import pandas as pd


class DataProfiler:
    """Generic, configuration-driven dataset profiler."""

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
                series = series.replace(
                    missing_value_markers,
                    pd.NA
                )

            non_null = series.dropna()

            column_info = {
                "data_type": str(dataframe[column].dtype),
                "total_values": int(len(series)),
                "missing_values": int(series.isna().sum()),
                "missing_percentage": round(
                    float(series.isna().mean() * 100), 2
                ),
                "unique_values": int(non_null.nunique()),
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
            "duplicate_rows": int(dataframe.duplicated().sum()),
            "columns": column_profiles
        }

    @staticmethod
    def _safe_number(value):
        if pd.isna(value):
            return None
        return float(value)