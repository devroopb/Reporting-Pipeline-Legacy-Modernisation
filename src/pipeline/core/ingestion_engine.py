
from datetime import datetime, timezone
from pathlib import Path

from src.pipeline.connectors.registry import create_default_registry
from src.pipeline.profiling.profiler import DataProfiler


class IngestionEngine:
    def __init__(self, connector=None, profiler=None, registry=None):
        self.profiler = profiler or DataProfiler()
        self.registry = registry or create_default_registry()

        # Preserve support for explicitly supplied custom connectors.
        self.connector = connector

    def ingest(self, source, filename=None, missing_value_markers=None):
        source_name = (
            filename
            or getattr(source, "name", None)
            or (Path(source).name if isinstance(source, (str, Path)) else None)
        )

        if not source_name:
            raise ValueError(
                "A filename is required to identify the file format."
            )

        connector = (
            self.connector
            if self.connector is not None
            else self.registry.get_connector(source_name)
        )

        dataframe, source_metadata = connector.read_with_metadata(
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