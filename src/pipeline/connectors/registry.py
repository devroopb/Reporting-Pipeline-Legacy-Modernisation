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
    """Resolves file extensions to their ingestion connectors."""

    def __init__(self):
        self._connectors = {}

    @staticmethod
    def _normalise_extension(extension):
        extension = str(extension).strip().lower()

        if not extension.startswith("."):
            extension = f".{extension}"

        return extension

    def register(self, extensions, connector):
        for extension in extensions:
            self._connectors[self._normalise_extension(extension)] = connector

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
        return sorted(self._connectors)


def create_default_registry():
    registry = ConnectorRegistry()

    connector_groups = [
        (["csv", "tsv", "txt"], CSVConnector()),
        (["xlsx", "xls", "xlsm"], ExcelConnector()),
        (["json", "jsonl"], JSONConnector()),
        (["xml"], XMLConnector()),
        (["log", "gz"], LogConnector()),
        (["dat"], FixedWidthConnector()),
        (["parquet"], ParquetConnector()),
        (["dbf"], DBFConnector()),
    ]

    for extensions, connector in connector_groups:
        registry.register(extensions, connector)

    return registry