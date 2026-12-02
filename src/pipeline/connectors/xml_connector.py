
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET

import pandas as pd


class XMLConnector:
    """Reads XML documents and extracts record-based structures."""

    def read(self, source, filename=None):
        dataframe, _ = self.read_with_metadata(source, filename)
        return dataframe

    def read_with_metadata(self, source, filename=None):
        raw_bytes, source_name, source_kind = self._load_source(
            source, filename
        )

        if Path(source_name).suffix.lower() != ".xml":
            raise ValueError("Only XML files are supported.")

        try:
            root = ET.parse(BytesIO(raw_bytes)).getroot()
        except ET.ParseError as exc:
            raise ValueError(f"Invalid XML document: {exc}") from exc

        record_parent, record_tag = self._find_record_group(root)

        if record_parent is not None:
            elements = [
                child
                for child in list(record_parent)
                if self._local_name(child.tag) == record_tag
            ]

            records = [self._element_to_dict(element) for element in elements]
            structure = (
                f"Repeated XML elements: {record_tag}"
            )
        else:
            records = [self._element_to_dict(root)]
            structure = "Single XML root element"

        if not records:
            raise ValueError("The XML document contains no records.")

        dataframe = pd.json_normalize(records, sep=".")

        metadata = {
            "source_name": source_name,
            "source_kind": source_kind,
            "source_format": "XML",
            "file_size_bytes": len(raw_bytes),
            "root_element": self._local_name(root.tag),
            "record_element": record_tag or self._local_name(root.tag),
            "data_structure": structure,
        }

        return dataframe, metadata

    def _find_record_group(self, root):
        """Find a parent containing repeated child elements."""

        candidates = []

        for parent in root.iter():
            child_tags = [
                self._local_name(child.tag)
                for child in list(parent)
            ]

            repeated_tags = {
                tag for tag in child_tags if child_tags.count(tag) > 1
            }

            for tag in repeated_tags:
                matching_count = child_tags.count(tag)
                candidates.append((parent, tag, matching_count))

        if not candidates:
            return None, None

        # Prefer the group with the largest number of repeated records.
        parent, tag, _ = max(
            candidates,
            key=lambda candidate: candidate[2],
        )

        return parent, tag

    def _element_to_dict(self, element):
        """Convert an XML element into a nested dictionary."""

        result = {}

        for key, value in element.attrib.items():
            result[f"@{key}"] = value

        children = list(element)

        if children:
            grouped = {}

            for child in children:
                name = self._local_name(child.tag)
                value = self._element_to_dict(child)

                if name not in grouped:
                    grouped[name] = value
                elif isinstance(grouped[name], list):
                    grouped[name].append(value)
                else:
                    grouped[name] = [grouped[name], value]

            result.update(grouped)

        text = (element.text or "").strip()

        if text:
            if result:
                result["#text"] = text
            else:
                return text

        return result

    @staticmethod
    def _local_name(tag):
        """Remove an XML namespace from an element name."""

        return tag.split("}", 1)[-1] if "}" in tag else tag

    def _load_source(self, source, filename=None):
        if isinstance(source, (str, Path)):
            path = Path(source)

            if not path.exists():
                raise FileNotFoundError(f"File not found: {path}")

            if not path.is_file():
                raise ValueError(f"Not a file: {path}")

            return path.read_bytes(), path.name, "filesystem"

        source_name = (
            filename
            or getattr(source, "name", None)
            or "uploaded_dataset.xml"
        )

        if hasattr(source, "getvalue"):
            content = source.getvalue()
        elif hasattr(source, "read"):
            if hasattr(source, "seek"):
                source.seek(0)

            content = source.read()

            if hasattr(source, "seek"):
                source.seek(0)
        else:
            raise TypeError(
                "Source must be a file path or file-like object."
            )

        if isinstance(content, str):
            content = content.encode("utf-8")

        if not isinstance(content, bytes):
            raise TypeError("XML source must provide bytes or text.")

        return content, str(source_name), "file_upload"