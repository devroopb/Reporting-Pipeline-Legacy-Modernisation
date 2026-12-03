
from decimal import Decimal, InvalidOperation

import pandas as pd


class TransformationError(Exception):
    """Raised when a mapping specification cannot be applied."""


class TransformationEngine:
    """
    Applies an approved mapping specification to a source DataFrame.

    The engine is independent of Streamlit and can be reused by
    other applications.

    Conversion failures are recorded instead of silently dropping
    records. Unmapped source columns and their original values are
    retained separately in the result.
    """

    def transform(self, dataframe, specification):
        if not isinstance(dataframe, pd.DataFrame):
            raise TransformationError(
                "The source dataset must be a pandas DataFrame."
            )

        if not isinstance(specification, dict):
            raise TransformationError(
                "The mapping specification must be a dictionary."
            )

        mappings = specification.get("mappings")
        target_schema = specification.get("target_schema")

        if not isinstance(mappings, list):
            raise TransformationError(
                "The specification must contain a mappings list."
            )

        if not isinstance(target_schema, list):
            raise TransformationError(
                "The specification must contain a target_schema list."
            )

        source_columns = set(dataframe.columns)
        target_names = set()
        mapping_by_target = {}

        # -------------------------------------------------
        # Validate target schema
        # -------------------------------------------------

        for field in target_schema:
            if not isinstance(field, dict):
                raise TransformationError(
                    "Every target schema field must be an object."
                )

            name = field.get("name")
            data_type = field.get("data_type")

            if not name or not data_type:
                raise TransformationError(
                    "Every target field needs a name and data type."
                )

            name = str(name)

            if name in target_names:
                raise TransformationError(
                    f"Duplicate target field: {name}"
                )

            target_names.add(name)

        # -------------------------------------------------
        # Validate mappings
        # -------------------------------------------------

        mapped_sources = set()

        for mapping in mappings:
            if not isinstance(mapping, dict):
                raise TransformationError(
                    "Every mapping must be an object."
                )

            source = mapping.get("source_column")
            target = mapping.get("target_field")

            if source is None or target is None:
                raise TransformationError(
                    "Each mapping requires source_column and target_field."
                )

            source = str(source)
            target = str(target)

            if source not in source_columns:
                raise TransformationError(
                    f"Mapped source column does not exist: {source}"
                )

            if target not in target_names:
                raise TransformationError(
                    f"Mapped target field does not exist: {target}"
                )

            if source in mapped_sources:
                raise TransformationError(
                    f"Source column is mapped more than once: {source}"
                )

            if target in mapping_by_target:
                raise TransformationError(
                    f"Target field has multiple mappings: {target}"
                )

            mapped_sources.add(source)
            mapping_by_target[target] = source

        # -------------------------------------------------
        # Build output without modifying the source
        # -------------------------------------------------

        output = pd.DataFrame(index=dataframe.index)
        errors = []

        for field in target_schema:
            target_name = str(field["name"])
            data_type = str(field["data_type"]).lower()
            nullable = bool(field.get("nullable", True))

            source_name = mapping_by_target.get(target_name)

            if source_name is None:
                output[target_name] = pd.Series(
                    pd.NA,
                    index=dataframe.index,
                    dtype="object",
                )

                if not nullable:
                    for row_index in dataframe.index:
                        errors.append({
                            "row_index": row_index,
                            "source_column": None,
                            "target_field": target_name,
                            "original_value": None,
                            "error": "Required target field has no source mapping.",
                        })

                continue

            converted_values = []

            for row_index, original_value in dataframe[
                source_name
            ].items():

                try:
                    converted_value = self._convert_value(
                        original_value,
                        data_type,
                    )

                    if self._is_missing(converted_value) and not nullable:
                        raise ValueError(
                            "Required field cannot contain a missing value."
                        )

                    converted_values.append(converted_value)

                except Exception as error:
                    converted_values.append(pd.NA)

                    errors.append({
                        "row_index": row_index,
                        "source_column": source_name,
                        "target_field": target_name,
                        "original_value": original_value,
                        "error": str(error),
                    })

            output[target_name] = pd.Series(
                converted_values,
                index=dataframe.index,
            )

        # -------------------------------------------------
        # Preserve unmapped source data
        # -------------------------------------------------

        unmapped_columns = [
            column
            for column in dataframe.columns
            if column not in mapped_sources
        ]

        unmapped_data = dataframe[unmapped_columns].copy()

        # -------------------------------------------------
        # Summary and results
        # -------------------------------------------------

        error_dataframe = pd.DataFrame(
            errors,
            columns=[
                "row_index",
                "source_column",
                "target_field",
                "original_value",
                "error",
            ],
        )

        return {
            "dataframe": output,
            "errors": error_dataframe,
            "unmapped_source_columns": unmapped_columns,
            "unmapped_source_data": unmapped_data,
            "summary": {
                "record_count": len(output),
                "column_count": len(output.columns),
                "conversion_error_count": len(errors),
                "unmapped_column_count": len(unmapped_columns),
                "source_record_count": len(dataframe),
            },
        }

    @staticmethod
    def _is_missing(value):
        if value is None or value is pd.NA:
            return True

        try:
            result = pd.isna(value)
            return bool(result)
        except (TypeError, ValueError):
            return False

    def _convert_value(self, value, data_type):
        if self._is_missing(value):
            return pd.NA

        if data_type in ("string", "str", "text"):
            return str(value)

        if data_type in ("integer", "int"):
            numeric = pd.to_numeric(value, errors="raise")

            if float(numeric) != int(float(numeric)):
                raise ValueError(
                    f"Cannot convert {value!r} to an integer without losing precision."
                )

            return int(numeric)

        if data_type in ("float", "double"):
            return float(pd.to_numeric(value, errors="raise"))

        if data_type in ("decimal", "numeric"):
            try:
                return Decimal(str(value))
            except (InvalidOperation, ValueError):
                raise ValueError(
                    f"Cannot convert {value!r} to a decimal."
                )

        if data_type in ("boolean", "bool"):
            if isinstance(value, bool):
                return value

            if isinstance(value, (int, float)) and value in (0, 1):
                return bool(value)

            normalised = str(value).strip().lower()

            true_values = {"true", "1", "yes", "y"}
            false_values = {"false", "0", "no", "n"}

            if normalised in true_values:
                return True

            if normalised in false_values:
                return False

            raise ValueError(
                f"Cannot interpret {value!r} as a boolean."
            )

        if data_type == "date":
            return pd.to_datetime(
                value,
                errors="raise",
            ).date()

        if data_type in ("datetime", "timestamp"):
            return pd.to_datetime(
                value,
                errors="raise",
            )

        raise ValueError(
            f"Unsupported target data type: {data_type}"
        )