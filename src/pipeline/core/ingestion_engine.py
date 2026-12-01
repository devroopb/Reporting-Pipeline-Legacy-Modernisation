
from datetime import datetime, timezone

from src.pipeline.connectors.csv_connector import CSVConnector
from src.pipeline.profiling.profiler import DataProfiler


class IngestionEngine:
    def __init__(self, connector=None, profiler=None):
        self.connector = connector or CSVConnector()
        self.profiler = profiler or DataProfiler()

    def ingest(self, source, filename=None, missing_value_markers=None):
        dataframe, source_metadata = self.connector.read_with_metadata(
            source,
            filename=filename,
        )

        profile = self.profiler.profile(
            dataframe,
            missing_value_markers=missing_value_markers,
        )

        metadata = {
            **source_metadata,
            "ingested_at_utc": datetime.now(timezone.utc).isoformat(),
            "record_count": len(dataframe),
            "column_count": len(dataframe.columns),
        }

        return {
            "dataframe": dataframe,
            "metadata": metadata,
            "profile": profile,
        }
