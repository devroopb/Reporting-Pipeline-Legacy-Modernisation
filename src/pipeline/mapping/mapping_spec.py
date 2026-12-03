import json
from datetime import datetime, timezone
from pathlib import Path


class MappingSpec:
    """Create, validate and export reusable schema mapping specifications."""

    VERSION = "1.0"

    @staticmethod
    def create(source_name, source_columns, target_schema, mappings):
        return {
            "specification_version": MappingSpec.VERSION,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "source": {"name": source_name, "columns": source_columns},
            "target_schema": target_schema,
            "mappings": mappings,
        }

    @staticmethod
    def validate(specification):
        if not isinstance(specification, dict):
            raise ValueError("Mapping specification must be a dictionary.")

        required = {"specification_version", "source", "target_schema", "mappings"}
        missing = required - specification.keys()
        if missing:
            raise ValueError(f"Mapping specification is missing: {sorted(missing)}")

        source = specification["source"]
        schema = specification["target_schema"]
        mappings = specification["mappings"]

        if not isinstance(source, dict) or not isinstance(source.get("columns"), list):
            raise ValueError("Specification source must contain a columns list.")
        if not isinstance(schema, list) or not all(
            isinstance(field, dict) and isinstance(field.get("name"), str)
            for field in schema
        ):
            raise ValueError("Target schema must contain valid named fields.")
        if not isinstance(mappings, list):
            raise ValueError("Mappings must be provided as a list.")

        source_columns = set(source["columns"])
        target_fields = {field["name"] for field in schema}
        used_sources, used_targets = set(), set()

        for index, mapping in enumerate(mappings):
            if not isinstance(mapping, dict):
                raise ValueError(f"Mapping {index + 1} must be a dictionary.")

            source_name = mapping.get("source_column")
            target = mapping.get("target_field")

            if source_name not in source_columns:
                raise ValueError(f"Unknown source column in mapping: {source_name}")
            if target not in target_fields:
                raise ValueError(f"Unknown target field in mapping: {target}")
            if source_name in used_sources:
                raise ValueError(f"Source column mapped more than once: {source_name}")
            if target in used_targets:
                raise ValueError(f"Target field mapped more than once: {target}")

            used_sources.add(source_name)
            used_targets.add(target)

        return True

    @staticmethod
    def export_json(specification, destination):
        MappingSpec.validate(specification)
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(specification, indent=4, ensure_ascii=False),
            encoding="utf-8",
        )
        return path

    @staticmethod
    def load_json(source):
        with Path(source).open("r", encoding="utf-8") as file:
            specification = json.load(file)

        MappingSpec.validate(specification)
        return specification