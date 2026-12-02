
from pathlib import Path

from src.pipeline.connectors.csv_connector import CSVConnector
from src.pipeline.connectors.excel_connector import ExcelConnector
from src.pipeline.connectors.json_connector import JSONConnector
from src.pipeline.connectors.xml_connector import XMLConnector
from src.pipeline.connectors.log_connector import LogConnector
from src.pipeline.connectors.fixed_width_connector import FixedWidthConnector
from src.pipeline.connectors.parquet_connector import ParquetConnector
from src.pipeline.connectors.dbf_connector import DBFConnector


class ConnectorRegistry:
    """Maps file extensions to their ingestion connectors."""

    def __init__(self):
        self._connectors = {}

    def register(self, extensions, connector):
        for extension in extensions:
            normalized = extension.lower()

            if not normalized.startswith("."):
                normalized = f".{normalized}"

            self._connectors[normalized] = connector

    def get_connector(self, filename):
        extension = Path(filename).suffix.lower()
        connector = self._connectors.get(extension)

        if connector is None:
            supported = ", ".join(self.supported_extensions)

            raise ValueError(
                f"Unsupported file format: {extension or 'unknown'}. "
                f"Currently supported formats: {supported}"
            )

        return connector

    @property
    def supported_extensions(self):
        return sorted(self._connectors.keys())


def create_default_registry():
    registry = ConnectorRegistry()

    registry.register(
        [".csv", ".tsv", ".txt"],
        CSVConnector(),
    )

    registry.register(
        [".xlsx", ".xls", ".xlsm"],
        ExcelConnector(),
    )

    registry.register(
        [".json", ".jsonl"],
        JSONConnector(),
    )

    registry.register(
        [".xml"],
        XMLConnector(),
    )

    registry.register(
        [".log", ".gz"],
        LogConnector(),
    )

    registry.register(
        [".dat"],
        FixedWidthConnector(),
    )

    registry.register(
        [".parquet"],
        ParquetConnector(),
    )

    registry.register(
        [".dbf"],
        DBFConnector(),
    )

    return registry