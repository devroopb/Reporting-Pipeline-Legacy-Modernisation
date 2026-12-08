from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd
from pandas.api import types as ptypes


ValidationError = ValueError

ISSUE_COLUMNS = [
    "row_index", "field", "value", "issue",
    "issue_type", "issue_code", "severity",
]
WARNING_COLUMNS = [
    "row_index", "field", "value", "warning",
    "warning_type", "warning_code", "severity",
]
CLEANING_COLUMNS = [
    "row_index", "field", "original_value",
    "cleaned_value", "rule_id", "rule_name",
]


class ValidationEngine:
    """Deterministic validation with optional approved AI cleaning."""

    def __init__(
        self,
        use_ai: bool = True,
        ai_sample_size: int = 50,
        minimum_ai_confidence: float = 0.75,
        maximum_rejected_rate: float = 0.05,
    ):
        self.use_ai = use_ai
        self.ai_sample_size = min(max(1, int(ai_sample_size)), 50)
        self.minimum_ai_confidence = minimum_ai_confidence
        self.maximum_rejected_rate = maximum_rejected_rate

    def analyse_with_ai(
        self,
        dataframe: pd.DataFrame,
        specification: dict,
    ) -> dict:
        if not self.use_ai:
            return {
                "status": "disabled",
                "dataset_assessment": "AI analysis is disabled.",
                "rules": [],
                "observations": [],
                "rule_count": 0,
            }

        try:
            from src.pipeline.validation.ai_validation_analyser import (
                AIValidationAnalyser,
            )

            analyser = AIValidationAnalyser(
                sample_size=self.ai_sample_size,
                minimum_confidence=self.minimum_ai_confidence,
            )
            return analyser.analyse(dataframe, specification)

        except Exception as error:
            return {
                "status": "unavailable",
                "dataset_assessment": (
                    "Gemini analysis is unavailable. "
                    "Deterministic validation can still be run."
                ),
                "rules": [],
                "observations": [],
                "rule_count": 0,
                "error": str(error),
            }

    def validate(
        self,
        transformation_result: dict[str, Any],
        specification: dict[str, Any],
        approved_ai_rules: list[dict] | None = None,
        ai_analysis: dict | None = None,
    ) -> dict[str, Any]:

        if not isinstance(transformation_result, dict):
            raise ValidationError(
                "Transformation result must be a dictionary."
            )

        if not isinstance(specification, dict):
            raise ValidationError(
                "Mapping specification must be a dictionary."
            )

        dataframe = transformation_result.get("dataframe")

        if not isinstance(dataframe, pd.DataFrame):
            raise ValidationError(
                "Transformation result does not contain a valid dataframe."
            )

        if not dataframe.index.is_unique:
            raise ValidationError(
                "Duplicate index labels are not supported for row-level validation."
            )

        target_fields = self._get_target_fields(specification)

        if not target_fields:
            raise ValidationError(
                "The mapping specification contains no target fields."
            )

        target_columns = [
            self._field_name(field)
            for field in target_fields
            if self._field_name(field)
        ]

        missing_columns = [
            column for column in target_columns
            if column not in dataframe.columns
        ]

        if missing_columns:
            raise ValidationError(
                "Missing target columns: " + ", ".join(missing_columns)
            )

        data = dataframe.copy()
        issues = []
        warnings = []
        cleaning_log = []
        rejected_indices = set()

        def add_issue(
            row_index,
            field,
            value,
            message,
            issue_type,
            issue_code,
        ):
            issues.append({
                "row_index": row_index,
                "field": field,
                "value": self._display_value(value),
                "issue": message,
                "issue_type": issue_type,
                "issue_code": issue_code,
                "severity": "error",
            })
            rejected_indices.add(row_index)

        def add_warning(
            row_index,
            field,
            value,
            message,
            warning_type,
            warning_code,
        ):
            warnings.append({
                "row_index": row_index,
                "field": field,
                "value": self._display_value(value),
                "warning": message,
                "warning_type": warning_type,
                "warning_code": warning_code,
                "severity": "warning",
            })

        automatic_cleaning_count = self._trim_target_whitespace(
            data,
            target_fields,
            cleaning_log,
        )

        applied_rules = self._apply_approved_ai_rules(
            data,
            target_fields,
            approved_ai_rules or [],
            cleaning_log,
            add_warning,
        )

        self._process_transformation_errors(
            transformation_result.get("errors", []),
            data,
            add_issue,
        )

        for field_spec in target_fields:
            column = self._field_name(field_spec)

            if not column or column not in data.columns:
                continue

            missing_mask = self._missing_mask(data[column])

            if not self._is_nullable(field_spec):
                for row_index in data.index[missing_mask]:
                    add_issue(
                        row_index,
                        column,
                        data.at[row_index, column],
                        "Required target value is missing.",
                        "Required Field",
                        "REQUIRED_VALUE_MISSING",
                    )

            self._validate_data_type(
                data, column, field_spec, add_issue
            )

            self._run_field_rules(
                data, column, field_spec, add_issue, add_warning
            )

        for field_spec in target_fields:
            column = self._field_name(field_spec)

            if (
                column
                and column in data.columns
                and self._is_unique(field_spec)
            ):
                self._check_unique_field(data, column, add_issue)

        if target_columns and not data.empty:
            duplicate_mask = data.duplicated(
                subset=target_columns,
                keep="first",
            )

            for row_index in data.index[duplicate_mask]:
                add_issue(
                    row_index,
                    "__record__",
                    None,
                    "Record duplicates an earlier record; the first occurrence was retained.",
                    "Duplicate Record",
                    "DUPLICATE_RECORD",
                )

        for column in (
            transformation_result.get("unmapped_source_columns", []) or []
        ):
            add_warning(
                None,
                str(column),
                None,
                "Source column is not mapped to the target schema and was left untouched.",
                "Unmapped Column",
                "UNMAPPED_SOURCE_COLUMN",
            )

        rejected_indices = {
            index for index in rejected_indices if index in data.index
        }

        rejected_mask = data.index.isin(rejected_indices)
        rejected_data = data.loc[rejected_mask].copy()
        valid_data = data.loc[~rejected_mask].copy()

        issues_df = pd.DataFrame(issues, columns=ISSUE_COLUMNS)
        warnings_df = pd.DataFrame(warnings, columns=WARNING_COLUMNS)
        cleaning_df = pd.DataFrame(cleaning_log, columns=CLEANING_COLUMNS)

        total_records = len(data)
        valid_records = len(valid_data)
        rejected_records = len(rejected_data)
        accounted_records = valid_records + rejected_records

        rejected_rate = (
            rejected_records / total_records if total_records else 0.0
        )

        transformation_summary = transformation_result.get("summary", {})
        source_record_count = transformation_summary.get(
            "source_record_count", total_records
        )

        summary = {
            "total_records": total_records,
            "valid_records": valid_records,
            "rejected_records": rejected_records,
            "issue_count": len(issues_df),
            "warning_count": len(warnings_df),
            "cleaned_value_count": len(cleaning_df),
            "automatic_whitespace_cleaning_count": automatic_cleaning_count,
            "approved_ai_rule_count": len(applied_rules),
            "rejected_rate": round(rejected_rate, 4),
            "maximum_rejected_rate": self.maximum_rejected_rate,
            "threshold_exceeded": (
                rejected_rate > self.maximum_rejected_rate
            ),
            "reconciliation_passed": (
                accounted_records == total_records
            ),
            "source_record_count": source_record_count,
            "accounted_records": accounted_records,
        }

        return {
            "valid_data": valid_data,
            "rejected_data": rejected_data,
            "quarantined_data": rejected_data,
            "issues": issues_df,
            "warnings": warnings_df,
            "cleaning_log": cleaning_df,
            "approved_ai_rules": applied_rules,
            "target_columns": target_columns,
            "required_columns": [
                self._field_name(field)
                for field in target_fields
                if (
                    self._field_name(field)
                    and not self._is_nullable(field)
                )
            ],
            "ai_analysis": ai_analysis or {
                "status": "not_run",
                "dataset_assessment": "Gemini analysis was not run.",
                "rules": [],
                "observations": [],
            },
            "summary": summary,
        }

    # --------------------------------------------------------------
    # Automatic whitespace cleaning
    # --------------------------------------------------------------

    def _trim_target_whitespace(
        self,
        data,
        target_fields,
        cleaning_log,
    ):
        cleaned_count = 0

        for field_spec in target_fields:
            column = self._field_name(field_spec)

            if not column or column not in data.columns:
                continue

            series = data[column]

            if not (
                ptypes.is_object_dtype(series)
                or ptypes.is_string_dtype(series)
            ):
                continue

            mask = series.map(
                lambda value: (
                    isinstance(value, str)
                    and value != value.strip()
                )
            )

            for row_index in data.index[mask]:
                original = data.at[row_index, column]
                cleaned = original.strip()
                data.at[row_index, column] = cleaned

                cleaning_log.append({
                    "row_index": row_index,
                    "field": column,
                    "original_value": self._display_value(original),
                    "cleaned_value": self._display_value(cleaned),
                    "rule_id": "AUTO_TRIM_WHITESPACE",
                    "rule_name": "Automatic surrounding whitespace removal",
                })

                cleaned_count += 1

        return cleaned_count

    # --------------------------------------------------------------
    # Approved AI cleaning
    # --------------------------------------------------------------

    def _apply_approved_ai_rules(
        self,
        data,
        target_fields,
        approved_rules,
        cleaning_log,
        add_warning,
    ):
        schema = {
            self._field_name(field): field
            for field in target_fields
            if self._field_name(field)
        }

        applied = []

        for rule in approved_rules:
            if not isinstance(rule, dict):
                continue

            rule_type = rule.get("rule_type")
            field = rule.get("field")
            rule_id = str(rule.get("id", "AI"))
            parameters = rule.get("parameters", {})

            if field not in data.columns or field not in schema:
                continue

            if not isinstance(parameters, dict):
                continue

            if not (
                ptypes.is_object_dtype(data[field])
                or ptypes.is_string_dtype(data[field])
            ):
                continue

            transform = None
            mask = None
            requires_object_dtype = False

            if rule_type == "placeholder_to_null":
                if not self._is_nullable(schema[field]):
                    continue

                values = parameters.get("values", [])

                if not isinstance(values, list) or not values:
                    continue

                tokens = {
                    str(value).strip().casefold()
                    for value in values
                }

                mask = data[field].map(
                    lambda value: (
                        isinstance(value, str)
                        and value.strip().casefold() in tokens
                    )
                )
                transform = lambda value: pd.NA

            elif rule_type == "case_normalization":
                mode = parameters.get("normalization")

                if mode not in {"lower", "upper", "title"}:
                    continue

                normalizer = {
                    "lower": str.lower,
                    "upper": str.upper,
                    "title": str.title,
                }[mode]

                mask = data[field].map(
                    lambda value: (
                        isinstance(value, str)
                        and value != normalizer(value)
                    )
                )
                transform = lambda value: (
                    normalizer(value)
                    if isinstance(value, str)
                    else value
                )

            elif rule_type == "categorical_mapping":
                mapping = parameters.get("mapping")

                if not isinstance(mapping, dict) or not mapping:
                    continue

                mask = data[field].map(
                    lambda value: (
                        isinstance(value, str)
                        and value in mapping
                        and mapping[value] != value
                    )
                )
                transform = lambda value: (
                    mapping.get(value, value)
                    if isinstance(value, str)
                    else value
                )

            elif rule_type == "date_normalization":
                input_formats = parameters.get("input_formats")
                output_format = parameters.get("output_format")

                if (
                    not isinstance(input_formats, list)
                    or not input_formats
                    or not isinstance(output_format, str)
                ):
                    continue

                def parse_date(value):
                    if not isinstance(value, str):
                        return value

                    for date_format in input_formats:
                        try:
                            parsed = datetime.strptime(
                                value,
                                date_format,
                            )
                            return parsed.strftime(output_format)
                        except (TypeError, ValueError):
                            continue

                    return value

                mask = data[field].map(
                    lambda value: (
                        isinstance(value, str)
                        and parse_date(value) != value
                    )
                )
                transform = parse_date

            elif rule_type == "numeric_normalization":
                decimal_separator = parameters.get(
                    "decimal_separator"
                )
                thousands_separator = parameters.get(
                    "thousands_separator"
                )
                currency_symbols = parameters.get(
                    "currency_symbols", []
                )

                # Accept both parameter names for compatibility.
                parentheses_negative = parameters.get(
                    "negative_parentheses",
                    parameters.get("parentheses_negative", False),
                )

                if (
                    decimal_separator not in {".", ","}
                    or thousands_separator not in {".", ",", None}
                    or decimal_separator == thousands_separator
                    or not isinstance(currency_symbols, list)
                    or not all(
                        isinstance(symbol, str)
                        for symbol in currency_symbols
                    )
                    or not isinstance(parentheses_negative, bool)
                ):
                    continue

                def parse_number(value):
                    if not isinstance(value, str):
                        return value

                    text = value.strip()

                    if not text:
                        return value

                    negative = False

                    if (
                        parentheses_negative
                        and text.startswith("(")
                        and text.endswith(")")
                    ):
                        negative = True
                        text = text[1:-1].strip()

                    for symbol in currency_symbols:
                        if symbol:
                            text = text.replace(symbol, "")

                    text = re.sub(r"\s+", "", text)

                    if thousands_separator:
                        text = text.replace(
                            thousands_separator,
                            "",
                        )

                    if decimal_separator != ".":
                        text = text.replace(
                            decimal_separator,
                            ".",
                        )

                    if not re.fullmatch(
                        r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)",
                        text,
                    ):
                        return value

                    try:
                        number = Decimal(text)

                        if negative:
                            number = -abs(number)

                        if not number.is_finite():
                            return value

                        if number == number.to_integral_value():
                            return int(number)

                        return float(number)

                    except (InvalidOperation, ValueError):
                        return value

                mask = data[field].map(
                    lambda value: (
                        isinstance(value, str)
                        and not isinstance(parse_number(value), str)
                    )
                )
                transform = parse_number

                # Pandas StringDtype rejects numeric assignments.
                # Convert to object before inserting numeric values.
                requires_object_dtype = True

            else:
                continue

            if mask is None or transform is None:
                continue

            changed_indices = data.index[mask]

            if len(changed_indices) == 0:
                continue

            if requires_object_dtype:
                data[field] = data[field].astype(object)

            changed_count = 0

            for row_index in changed_indices:
                original = data.at[row_index, field]
                cleaned = transform(original)

                if (
                    isinstance(cleaned, str)
                    and isinstance(original, str)
                    and cleaned == original
                ):
                    continue

                if self._is_missing(cleaned) and self._is_missing(original):
                    continue

                data.at[row_index, field] = cleaned

                cleaning_log.append({
                    "row_index": row_index,
                    "field": field,
                    "original_value": self._display_value(original),
                    "cleaned_value": self._display_value(cleaned),
                    "rule_id": rule_id,
                    "rule_name": str(rule.get("name", rule_type)),
                })

                add_warning(
                    row_index,
                    field,
                    cleaned,
                    f"Value was normalised using approved AI suggestion '{rule_id}'.",
                    "AI Cleaning",
                    "AI_CLEANING_APPLIED",
                )

                changed_count += 1

            if changed_count:
                applied.append({
                    "id": rule_id,
                    "rule_type": rule_type,
                    "field": field,
                    "name": str(rule.get("name", rule_type)),
                    "changed_records": changed_count,
                })

        return applied

    # --------------------------------------------------------------
    # Schema helpers
    # --------------------------------------------------------------

    @staticmethod
    def _get_target_fields(specification):
        fields = specification.get("target_schema", [])

        if isinstance(fields, dict):
            return [
                {"name": name, **details}
                if isinstance(details, dict)
                else {"name": name, "data_type": details}
                for name, details in fields.items()
            ]

        if isinstance(fields, list):
            return fields

        raise ValidationError(
            "target_schema must be a list or dictionary."
        )

    @staticmethod
    def _field_name(field_spec):
        if isinstance(field_spec, str):
            return field_spec

        if not isinstance(field_spec, dict):
            return None

        return (
            field_spec.get("name")
            or field_spec.get("field")
            or field_spec.get("target_field")
            or field_spec.get("column")
        )

    @staticmethod
    def _is_nullable(field_spec):
        return (
            True
            if isinstance(field_spec, str)
            else field_spec.get("nullable", True)
        )

    @staticmethod
    def _is_unique(field_spec):
        if isinstance(field_spec, str):
            return False

        return bool(
            field_spec.get("unique", False)
            or field_spec.get("primary_key", False)
            or field_spec.get("is_primary_key", False)
        )

    def _process_transformation_errors(
        self,
        errors,
        dataframe,
        add_issue,
    ):
        if errors is None:
            return

        if isinstance(errors, pd.DataFrame):
            records = errors.to_dict("records")
        elif isinstance(errors, list):
            records = errors
        else:
            return

        for error in records:
            if not isinstance(error, dict):
                continue

            row_index = error.get(
                "row_index",
                error.get("index"),
            )

            if row_index not in dataframe.index:
                continue

            field = (
                error.get("field")
                or error.get("column")
                or error.get("target_field")
                or "__transformation__"
            )

            value = (
                dataframe.at[row_index, field]
                if field in dataframe.columns
                else None
            )

            message = (
                error.get("message")
                or error.get("error")
                or error.get("issue")
                or "Transformation failed for this record."
            )

            add_issue(
                row_index,
                str(field),
                value,
                str(message),
                "Transformation Error",
                "TRANSFORMATION_ERROR",
            )

    def _validate_data_type(
        self,
        data,
        column,
        field_spec,
        add_issue,
    ):
        if not isinstance(field_spec, dict):
            return

        expected = str(
            field_spec.get("data_type", "")
        ).lower()

        if not expected:
            return

        series = data[column]
        present = ~self._missing_mask(series)

        if expected in {"string", "str", "text"}:
            valid = series.map(
                lambda value: (
                    isinstance(value, str)
                    or self._is_missing(value)
                )
            )

        elif expected in {"integer", "int"}:
            numeric = pd.to_numeric(series, errors="coerce")
            valid = (
                numeric.notna()
                & (numeric % 1 == 0)
            ) | self._missing_mask(series)

        elif expected in {"float", "double", "decimal", "numeric"}:
            numeric = pd.to_numeric(series, errors="coerce")
            valid = numeric.notna() | self._missing_mask(series)

        elif expected in {"boolean", "bool"}:
            valid = series.map(
                lambda value: (
                    self._is_missing(value)
                    or isinstance(value, bool)
                    or (
                        isinstance(value, (int, float))
                        and value in (0, 1)
                    )
                    or (
                        isinstance(value, str)
                        and value.strip().casefold() in {
                            "true", "false", "1", "0",
                            "yes", "no", "y", "n",
                        }
                    )
                )
            )

        elif expected in {"date", "datetime", "timestamp"}:
            parsed = pd.to_datetime(series, errors="coerce")
            valid = parsed.notna() | self._missing_mask(series)

        else:
            return

        invalid_mask = present & ~valid

        for row_index in data.index[invalid_mask]:
            add_issue(
                row_index,
                column,
                data.at[row_index, column],
                f"Value does not match the configured {expected} data type.",
                "Data Type",
                "DATA_TYPE_MISMATCH",
            )

    def _run_field_rules(
        self,
        data,
        column,
        field_spec,
        add_issue,
        add_warning,
    ):
        if not isinstance(field_spec, dict):
            return

        series = data[column]
        allowed_values = field_spec.get("allowed_values")

        if allowed_values is not None:
            allowed = set(allowed_values)
            invalid = series.notna() & ~series.isin(allowed)

            for row_index in data.index[invalid]:
                add_issue(
                    row_index,
                    column,
                    data.at[row_index, column],
                    "Value is not in the configured allowed values.",
                    "Allowed Value",
                    "VALUE_NOT_ALLOWED",
                )

        minimum = field_spec.get("min_value")
        maximum = field_spec.get("max_value")

        if minimum is not None or maximum is not None:
            numeric = pd.to_numeric(series, errors="coerce")
            failures = series.notna() & numeric.isna()

            for row_index in data.index[failures]:
                add_issue(
                    row_index,
                    column,
                    data.at[row_index, column],
                    "Value could not be interpreted as a number.",
                    "Data Type",
                    "NUMERIC_CONVERSION_FAILED",
                )

            if minimum is not None:
                mask = numeric.notna() & (numeric < minimum)

                for row_index in data.index[mask]:
                    add_issue(
                        row_index,
                        column,
                        data.at[row_index, column],
                        f"Value is below the configured minimum ({minimum}).",
                        "Range",
                        "VALUE_BELOW_MINIMUM",
                    )

            if maximum is not None:
                mask = numeric.notna() & (numeric > maximum)

                for row_index in data.index[mask]:
                    add_issue(
                        row_index,
                        column,
                        data.at[row_index, column],
                        f"Value exceeds the configured maximum ({maximum}).",
                        "Range",
                        "VALUE_ABOVE_MAXIMUM",
                    )

        pattern = field_spec.get("pattern")

        if pattern:
            try:
                invalid = (
                    series.notna()
                    & ~series.astype(str).str.match(
                        pattern,
                        na=False,
                    )
                )
            except Exception as error:
                raise ValidationError(
                    f"Invalid validation pattern for '{column}': {error}"
                ) from error

            for row_index in data.index[invalid]:
                add_issue(
                    row_index,
                    column,
                    data.at[row_index, column],
                    "Value does not match the configured pattern.",
                    "Format",
                    "PATTERN_MISMATCH",
                )

        min_length = field_spec.get("min_length")
        max_length = field_spec.get("max_length")

        if min_length is not None or max_length is not None:
            lengths = series.dropna().astype(str).str.len()

            if min_length is not None:
                for row_index in lengths.index[lengths < min_length]:
                    add_issue(
                        row_index,
                        column,
                        data.at[row_index, column],
                        f"Value is shorter than {min_length} characters.",
                        "Length",
                        "VALUE_TOO_SHORT",
                    )

            if max_length is not None:
                for row_index in lengths.index[lengths > max_length]:
                    add_issue(
                        row_index,
                        column,
                        data.at[row_index, column],
                        f"Value exceeds {max_length} characters.",
                        "Length",
                        "VALUE_TOO_LONG",
                    )

        placeholders = field_spec.get("placeholder_values")

        if placeholders:
            tokens = {
                str(value).strip().casefold()
                for value in placeholders
            }

            mask = series.map(
                lambda value: (
                    isinstance(value, str)
                    and value.strip().casefold() in tokens
                )
            )

            for row_index in data.index[mask]:
                add_warning(
                    row_index,
                    column,
                    data.at[row_index, column],
                    "Value matches a configured placeholder token.",
                    "Placeholder Value",
                    "CONFIGURED_PLACEHOLDER",
                )

    @staticmethod
    def _check_unique_field(data, column, add_issue):
        series = data[column]
        mask = series.notna() & series.duplicated(keep="first")

        for row_index in data.index[mask]:
            add_issue(
                row_index,
                column,
                data.at[row_index, column],
                "Value duplicates an earlier record; the first occurrence was retained.",
                "Uniqueness",
                "DUPLICATE_KEY",
            )

    @staticmethod
    def _missing_mask(series):
        missing = series.isna()

        if (
            ptypes.is_object_dtype(series)
            or ptypes.is_string_dtype(series)
        ):
            missing = (
                missing
                | series.astype("string")
                .str.strip()
                .eq("")
                .fillna(False)
            )

        return missing

    @staticmethod
    def _is_missing(value):
        if value is None or value is pd.NA or value is pd.NaT:
            return True

        try:
            return bool(pd.isna(value))
        except (TypeError, ValueError):
            return False

    @classmethod
    def _display_value(cls, value):
        if cls._is_missing(value):
            return None

        if hasattr(value, "item"):
            try:
                return value.item()
            except (ValueError, AttributeError):
                pass

        return value