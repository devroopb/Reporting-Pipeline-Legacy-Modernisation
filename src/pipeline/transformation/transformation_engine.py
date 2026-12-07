
from decimal import Decimal, InvalidOperation

import pandas as pd


class TransformationError(Exception):
    """Raised when a mapping specification cannot be applied."""


class TransformationEngine:
    """
    Applies an approved mapping specification to a source DataFrame.

    Uses vectorised Pandas operations for common data types to improve
    performance on large datasets.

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

        # Validate target schema.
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

        # Validate mappings.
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

        # Build output columns independently, then construct the
        # DataFrame once instead of repeatedly inserting columns.
        output_columns = {}
        error_frames = []

        for field in target_schema:
            target_name = str(field["name"])
            data_type = str(field["data_type"]).lower()
            nullable = bool(field.get("nullable", True))

            source_name = mapping_by_target.get(target_name)

            if source_name is None:
                output_columns[target_name] = pd.Series(
                    pd.NA,
                    index=dataframe.index,
                    dtype="object",
                )

                if not nullable and len(dataframe):
                    error_frames.append(
                        self._build_error_frame(
                            dataframe.index,
                            target_name,
                            None,
                            None,
                            "Required target field has no source mapping.",
                        )
                    )

                continue

            source_series = dataframe[source_name]

            converted, errors = self._convert_series(
                source_series,
                data_type,
                nullable,
                source_name,
                target_name,
            )

            output_columns[target_name] = converted

            if not errors.empty:
                error_frames.append(errors)

        output = pd.DataFrame(
            output_columns,
            index=dataframe.index,
        )

        # Preserve unmapped source data.
        unmapped_columns = [
            column
            for column in dataframe.columns
            if column not in mapped_sources
        ]

        unmapped_data = dataframe[unmapped_columns].copy()

        if error_frames:
            error_dataframe = pd.concat(
                error_frames,
                ignore_index=True,
            )
        else:
            error_dataframe = pd.DataFrame(
                columns=[
                    "row_index",
                    "source_column",
                    "target_field",
                    "original_value",
                    "error",
                ]
            )

        return {
            "dataframe": output,
            "errors": error_dataframe,
            "unmapped_source_columns": unmapped_columns,
            "unmapped_source_data": unmapped_data,
            "summary": {
                "record_count": len(output),
                "column_count": len(output.columns),
                "conversion_error_count": len(error_dataframe),
                "unmapped_column_count": len(unmapped_columns),
                "source_record_count": len(dataframe),
            },
        }

    def _convert_series(
        self,
        series,
        data_type,
        nullable,
        source_name,
        target_name,
    ):
        """
        Convert a complete column using vectorised operations where
        possible. Only failed or invalid values are processed individually.
        """

        missing = series.isna()

        try:
            if data_type in ("string", "str", "text"):
                converted = series.astype("string")

            elif data_type in ("integer", "int"):
                numeric = pd.to_numeric(
                    series,
                    errors="coerce",
                )

                numeric_values = numeric.to_numpy(
                    dtype="float64",
                    na_value=float("nan"),
                )

                invalid = (
                    numeric.notna()
                    & (
                        ~pd.Series(
                            numeric_values,
                            index=series.index,
                        ).map(
                            lambda value: (
                                pd.isna(value)
                                or value.is_integer()
                            )
                        )
                    )
                )

                converted = numeric.mask(invalid, pd.NA)

                # Nullable integer dtype avoids converting missing
                # values into floating-point numbers.
                converted = converted.astype("Int64")

            elif data_type in ("float", "double"):
                converted = pd.to_numeric(
                    series,
                    errors="coerce",
                ).astype("Float64")

            elif data_type in ("boolean", "bool"):
                converted, invalid = self._convert_boolean_series(
                    series
                )

            elif data_type in ("date", "datetime", "timestamp"):
                converted = pd.to_datetime(
                    series,
                    errors="coerce",
                )

                if data_type == "date":
                    converted = converted.dt.date

            elif data_type in ("decimal", "numeric"):
                converted = self._convert_decimal_series(series)

            else:
                raise ValueError(
                    f"Unsupported target data type: {data_type}"
                )

            if data_type not in ("boolean", "bool"):
                invalid = converted.isna() & ~missing

            if not nullable:
                invalid = invalid | converted.isna()

            errors = self._build_conversion_errors(
                series,
                invalid,
                source_name,
                target_name,
                nullable,
            )

            converted = converted.mask(invalid, pd.NA)

            return converted, errors

        except Exception as error:
            # Preserve the original error-reporting behaviour for
            # unexpected column-level conversion failures.
            raise TransformationError(
                f"Could not transform '{source_name}' into "
                f"'{target_name}': {error}"
            ) from error

    @staticmethod
    def _convert_boolean_series(series):
        normalised = series.astype("string").str.strip().str.lower()

        true_values = {"true", "1", "yes", "y"}
        false_values = {"false", "0", "no", "n"}

        converted = pd.Series(
            pd.NA,
            index=series.index,
            dtype="boolean",
        )

        converted.loc[normalised.isin(true_values)] = True
        converted.loc[normalised.isin(false_values)] = False

        # Preserve actual boolean and numeric source values.
        converted.loc[series.map(
            lambda value: isinstance(value, bool) and value
        )] = True

        converted.loc[series.map(
            lambda value: isinstance(value, bool) and not value
        )] = False

        invalid = series.notna() & converted.isna()

        return converted, invalid

    @staticmethod
    def _convert_decimal_series(series):
        """
        Decimal conversion is not natively vectorised in Pandas.
        Keep the conversion isolated to this data type.
        """
        def convert(value):
            if pd.isna(value):
                return pd.NA

            try:
                return Decimal(str(value))
            except (InvalidOperation, ValueError):
                return pd.NA

        return series.map(convert)

    @staticmethod
    def _build_conversion_errors(
        series,
        invalid,
        source_name,
        target_name,
        nullable,
    ):
        positions = invalid[invalid].index

        if len(positions) == 0:
            return pd.DataFrame(
                columns=[
                    "row_index",
                    "source_column",
                    "target_field",
                    "original_value",
                    "error",
                ]
            )

        original_values = series.loc[positions]

        error_messages = []

        for value in original_values:
            if pd.isna(value):
                message = (
                    "Required field cannot contain a missing value."
                    if not nullable
                    else "Value could not be converted."
                )
            else:
                message = (
                    f"Cannot convert {value!r} to {target_name}."
                )

            error_messages.append(message)

        return pd.DataFrame({
            "row_index": positions,
            "source_column": source_name,
            "target_field": target_name,
            "original_value": original_values.to_numpy(),
            "error": error_messages,
        })

    @staticmethod
    def _build_error_frame(
        index,
        target_name,
        source_name,
        original_value,
        message,
    ):
        return pd.DataFrame({
            "row_index": index,
            "source_column": source_name,
            "target_field": target_name,
            "original_value": original_value,
            "error": message,
        })