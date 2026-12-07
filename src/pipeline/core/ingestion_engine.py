
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from src.pipeline.core.boundary_checks import check_dataframe_boundary
from src.pipeline.profiling.profiler import DataProfiler


class IngestionEngine:
    """Load a source dataset, perform boundary checks, then profile it."""

    def __init__(
        self,
        connector=None,
        profiler=None,
        registry=None,
        max_key_null_rate=0.05,
    ):
        self.profiler = profiler or DataProfiler()
        self.registry = registry
        self.connector = connector
        self.max_key_null_rate = max_key_null_rate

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

        if self.registry is None:
            from src.pipeline.connectors.registry import (
                create_default_registry,
            )

            self.registry = create_default_registry()

        return self.registry.get_connector(source_name)

    def ingest(
        self,
        source,
        filename=None,
        missing_value_markers=None,
    ):
        started_at = perf_counter()
        timings = {}

        source_name = self._resolve_source_name(
            source,
            filename,
        )

        connector = self._get_connector(source_name)

        # Stage 1: Read the source file.
        read_started = perf_counter()

        dataframe, source_metadata = connector.read_with_metadata(
            source,
            filename=filename,
        )

        timings["read_seconds"] = round(
            perf_counter() - read_started,
            3,
        )

        if dataframe is None:
            raise ValueError(
                "The ingestion connector returned no dataframe."
            )

        if not hasattr(dataframe, "columns"):
            raise TypeError(
                "The ingestion connector must return a Pandas dataframe."
            )

        if dataframe.empty:
            raise ValueError(
                "The source dataset contains no records."
            )

        # Stage 2: Check the dataframe boundary.
        # This checks structure and source contracts without modifying data.
        boundary_started = perf_counter()

        boundary_check = check_dataframe_boundary(
            dataframe,
            stage="ingestion",
            max_key_null_rate=self.max_key_null_rate,
        )

        timings["boundary_check_seconds"] = round(
            perf_counter() - boundary_started,
            3,
        )

        # Stage 3: Generate the dataset profile.
        profile_started = perf_counter()

        profile = self.profiler.profile(
            dataframe,
            missing_value_markers=missing_value_markers,
        )

        timings["profiling_seconds"] = round(
            perf_counter() - profile_started,
            3,
        )

        timings["total_seconds"] = round(
            perf_counter() - started_at,
            3,
        )

        metadata = {
            **source_metadata,
            "ingested_at_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "record_count": len(dataframe),
            "column_count": len(dataframe.columns),
            "ingestion_timings": timings,
        }

        return {
            "dataframe": dataframe,
            "metadata": metadata,
            "profile": profile,
            "boundary_check": boundary_check,
        }