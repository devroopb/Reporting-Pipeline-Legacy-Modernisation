import pandas as pd
import pytest

from src.pipeline.core.ingestion_engine import IngestionEngine
from src.pipeline.core.boundary_checks import BoundaryCheckError


class FakeConnector:
    def __init__(self, dataframe):
        self.dataframe = dataframe

    def read_with_metadata(self, source, filename=None):
        return self.dataframe.copy(), {
            "source_name": filename,
            "source_format": "CSV",
            "source_kind": "file",
            "file_size_bytes": 100,
            "encoding": "utf-8",
        }


class FakeProfiler:
    def profile(self, dataframe, missing_value_markers=None):
        return {"profiled_rows": len(dataframe)}


def test_ingestion_engine_runs_boundary_check_before_profiling():
    dataframe = pd.DataFrame({"record_id": [1, 2], "amount": [10.0, 20.0]})
    engine = IngestionEngine(
        connector=FakeConnector(dataframe),
        profiler=FakeProfiler(),
    )

    result = engine.ingest(object(), filename="legacy.csv")

    assert result["boundary_check"]["status"] == "passed"
    assert result["metadata"]["record_count"] == 2
    assert result["profile"]["profiled_rows"] == 2


def test_ingestion_engine_stops_when_boundary_contract_fails():
    dataframe = pd.DataFrame(columns=["record_id"])
    engine = IngestionEngine(
        connector=FakeConnector(dataframe),
        profiler=FakeProfiler(),
    )

    with pytest.raises(BoundaryCheckError):
        engine.ingest(object(), filename="empty.csv")
