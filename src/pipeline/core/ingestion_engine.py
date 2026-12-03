from datetime import datetime, timezone
from pathlib import Path

from src.pipeline.connectors.registry import create_default_registry
from src.pipeline.profiling.profiler import DataProfiler


class IngestionEngine:
    def __init__(self, connector=None, profiler=None, registry=None):
        self.profiler = profiler or DataProfiler()
        self.registry = registry or create_default_registry()
        self.connector = connector

    @staticmethod
    def _resolve_source_name(source, filename=None):
        if filename:
            return filename

        source_name = getattr(source, "name", None)
        if source_name:
            return source_name

        if isinstance(source, (str, Path)):
            return Path(source).name

        raise ValueError(
            "A filename is required to identify the file format."
        )

    def _get_connector(self, source_name):
        if self.connector is not None:
            return self.connector

        return self.registry.get_connector(source_name)

    def ingest(self, source, filename=None, missing_value_markers=None):
        source_name = self._resolve_source_name(source, filename)
        connector = self._get_connector(source_name)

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