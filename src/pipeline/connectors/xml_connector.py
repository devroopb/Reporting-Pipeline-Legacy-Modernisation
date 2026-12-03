from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET

import pandas as pd


class XMLConnector:
    """Read XML documents and extract record-based structures."""

    def read(self, source, filename=None):
        return self.read_with_metadata(source, filename)[0]

    def read_with_metadata(self, source, filename=None):
        raw, name, kind = self._load_source(source, filename)
        if Path(name).suffix.lower() != ".xml":
            raise ValueError("Only XML files are supported.")

        try:
            root = ET.parse(BytesIO(raw)).getroot()
        except ET.ParseError as exc:
            raise ValueError(f"Invalid XML document: {exc}") from exc

        parent, tag = self._find_record_group(root)
        elements = (
            [child for child in parent if self._local_name(child.tag) == tag]
            if parent is not None else [root]
        )
        records = [self._element_to_dict(element) for element in elements]
        if not records:
            raise ValueError("The XML document contains no records.")

        root_name = self._local_name(root.tag)
        dataframe = pd.json_normalize(records, sep=".")
        return dataframe, {
            "source_name": name,
            "source_kind": kind,
            "source_format": "XML",
            "file_size_bytes": len(raw),
            "root_element": root_name,
            "record_element": tag or root_name,
            "data_structure": (
                f"Repeated XML elements: {tag}"
                if parent is not None else "Single XML root element"
            ),
        }

    def _find_record_group(self, root):
        candidates = []
        for parent in root.iter():
            tags = [self._local_name(child.tag) for child in parent]
            for tag in set(tags):
                count = tags.count(tag)
                if count > 1:
                    candidates.append((parent, tag, count))
        if not candidates:
            return None, None
        parent, tag, _ = max(candidates, key=lambda item: item[2])
        return parent, tag

    def _element_to_dict(self, element):
        result = {f"@{key}": value for key, value in element.attrib.items()}

        for child in element:
            name = self._local_name(child.tag)
            value = self._element_to_dict(child)
            if name in result:
                if not isinstance(result[name], list):
                    result[name] = [result[name]]
                result[name].append(value)
            else:
                result[name] = value

        text = (element.text or "").strip()
        if text:
            return {**result, "#text": text} if result else text
        return result

    @staticmethod
    def _local_name(tag):
        return tag.split("}", 1)[-1]

    @staticmethod
    def _load_source(source, filename=None):
        if isinstance(source, (str, Path)):
            path = Path(source)
            if not path.is_file():
                raise FileNotFoundError(f"File not found: {path}")
            return path.read_bytes(), path.name, "filesystem"

        name = filename or getattr(source, "name", None) or "uploaded_dataset.xml"
        if hasattr(source, "getvalue"):
            content = source.getvalue()
        elif hasattr(source, "read"):
            if hasattr(source, "seek"):
                source.seek(0)
            content = source.read()
            if hasattr(source, "seek"):
                source.seek(0)
        else:
            raise TypeError("Source must be a file path or file-like object.")

        if isinstance(content, str):
            content = content.encode("utf-8")
        if not isinstance(content, bytes):
            raise TypeError("XML source must provide bytes or text.")
        return content, str(name), "file_upload"