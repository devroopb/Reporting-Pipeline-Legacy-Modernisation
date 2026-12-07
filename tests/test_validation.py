
import pandas as pd
import pytest

from src.pipeline.validation import ValidationEngine, ValidationError


@pytest.fixture
def specification():
    return {
        "specification_version": "1.0",
        "source": {
            "name": "test.csv",
            "columns": ["customer_id", "name", "amount"],
        },
        "target_schema": [
            {
                "name": "customer_id",
                "data_type": "integer",
                "nullable": False,
            },
            {
                "name": "name",
                "data_type": "string",
                "nullable": False,
            },
            {
                "name": "amount",
                "data_type": "float",
                "nullable": True,
            },
        ],
        "mappings": [
            {
                "source_column": "customer_id",
                "target_field": "customer_id",
            },
            {
                "source_column": "name",
                "target_field": "name",
            },
            {
                "source_column": "amount",
                "target_field": "amount",
            },
        ],
    }


@pytest.fixture
def transformation_result():
    dataframe = pd.DataFrame(
        {
            "customer_id": [101, 102, 103],
            "name": ["Alice", "Bob", "Charlie"],
            "amount": [125.5, 250.0, 75.0],
        }
    )

    return {
        "dataframe": dataframe,
        "errors": pd.DataFrame(
            columns=[
                "row_index",
                "source_column",
                "target_field",
                "original_value",
                "error",
            ]
        ),
        "unmapped_source_columns": ["legacy_note"],
        "unmapped_source_data": pd.DataFrame(
            {"legacy_note": ["A", "B", "C"]}
        ),
        "summary": {
            "record_count": 3,
            "column_count": 3,
            "conversion_error_count": 0,
            "unmapped_column_count": 1,
            "source_record_count": 3,
        },
    }


def test_all_valid_records_are_accepted(
    transformation_result, specification
):
    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["total_records"] == 3
    assert result["summary"]["valid_records"] == 3
    assert result["summary"]["rejected_records"] == 0
    assert result["summary"]["reconciliation_passed"] is True
    assert result["rejected_data"].empty


def test_transformation_errors_are_quarantined(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[1, "customer_id"] = pd.NA

    transformation_result["errors"] = pd.DataFrame([
        {
            "row_index": 1,
            "source_column": "customer_id",
            "target_field": "customer_id",
            "original_value": "invalid-id",
            "error": "Cannot convert invalid-id to an integer.",
        }
    ])

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["valid_records"] == 2
    assert result["summary"]["rejected_records"] == 1
    assert 1 in result["rejected_data"].index
    assert len(result["issues"]) >= 1


def test_missing_required_value_is_rejected(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[0, "name"] = pd.NA

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 1
    assert "Required Field" in result["issues"]["issue_type"].values


def test_empty_string_in_required_field_is_rejected(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[0, "name"] = ""

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 1
    assert "Required Field" in result["issues"]["issue_type"].values


def test_whitespace_only_required_value_is_rejected(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[0, "name"] = "   "

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 1
    assert "Required Field" in result["issues"]["issue_type"].values


def test_unmapped_columns_generate_warning(
    transformation_result, specification
):
    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["warning_count"] == 1
    assert result["summary"]["rejected_records"] == 0


def test_duplicate_index_labels_are_rejected(
    transformation_result, specification
):
    transformation_result["dataframe"].index = [0, 0, 1]

    with pytest.raises(ValidationError, match="duplicate index labels"):
        ValidationEngine().validate(
            transformation_result, specification
        )


def test_missing_target_column_raises_error(
    transformation_result, specification
):
    transformation_result["dataframe"] = (
        transformation_result["dataframe"].drop(columns=["amount"])
    )

    with pytest.raises(ValidationError, match="missing target columns"):
        ValidationEngine().validate(
            transformation_result, specification
        )


def test_reconciliation_accounts_for_every_record(
    transformation_result, specification
):
    result = ValidationEngine().validate(
        transformation_result, specification
    )

    summary = result["summary"]

    assert (
        summary["total_records"]
        == summary["valid_records"] + summary["rejected_records"]
    )


def test_exact_duplicate_records_are_rejected(
    transformation_result, specification
):
    dataframe = transformation_result["dataframe"]
    transformation_result["dataframe"] = pd.concat(
        [dataframe, dataframe.iloc[[0]]],
        ignore_index=True,
    )

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 1
    assert (
        result["issues"]["issue_type"] == "Duplicate Record"
    ).sum() == 1
    assert result["valid_data"].shape[0] == 3


def test_unique_field_rejects_repeated_values(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[1, "customer_id"] = 101
    specification["target_schema"][0]["unique"] = True

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 1
    assert "Uniqueness" in result["issues"]["issue_type"].values


def test_pattern_constraint_rejects_invalid_identifier(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[0, "name"] = "123"
    specification["target_schema"][1]["pattern"] = r"[A-Za-z]+"

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 1
    assert "Format" in result["issues"]["issue_type"].values


def test_allowed_values_constraint_rejects_invalid_category(
    transformation_result, specification
):
    transformation_result["dataframe"]["name"] = [
        "Alice",
        "Unknown",
        "Charlie",
    ]
    specification["target_schema"][1]["allowed_values"] = [
        "Alice",
        "Bob",
        "Charlie",
    ]

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 1
    assert "Allowed Value" in result["issues"]["issue_type"].values


def test_numeric_range_constraint_rejects_out_of_range_value(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[0, "amount"] = 2500.0
    specification["target_schema"][2]["max_value"] = 1000

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 1
    assert "Range" in result["issues"]["issue_type"].values


def test_nullable_unique_field_ignores_missing_values(
    transformation_result, specification
):
    transformation_result["dataframe"]["customer_id"] = [
        101,
        pd.NA,
        pd.NA,
    ]
    specification["target_schema"][0]["nullable"] = True
    specification["target_schema"][0]["unique"] = True

    result = ValidationEngine().validate(
        transformation_result, specification
    )

    assert result["summary"]["rejected_records"] == 0


def test_invalid_pattern_raises_validation_error(
    transformation_result, specification
):
    specification["target_schema"][1]["pattern"] = "["

    with pytest.raises(ValidationError, match="Invalid validation pattern"):
        ValidationEngine().validate(
            transformation_result, specification
        )


def test_approved_ai_trim_rule_cleans_values_and_records_audit(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[0, "name"] = " Alice "
    approved_rule = {
        "id": "AI001",
        "rule_type": "trim_whitespace",
        "field": "name",
        "name": "Trim surrounding whitespace",
        "parameters": {},
    }

    result = ValidationEngine().validate(
        transformation_result,
        specification,
        approved_ai_rules=[approved_rule],
    )

    assert result["valid_data"].loc[0, "name"] == "Alice"
    assert len(result["cleaning_log"]) == 1
    assert result["cleaning_log"].iloc[0]["original_value"] == " Alice "
    assert result["cleaning_log"].iloc[0]["cleaned_value"] == "Alice"
    assert result["summary"]["cleaned_value_count"] == 1


def test_unapproved_ai_rule_does_not_modify_data(
    transformation_result, specification
):
    transformation_result["dataframe"].loc[0, "name"] = " Alice "
    result = ValidationEngine().validate(
        transformation_result,
        specification,
        approved_ai_rules=[],
    )

    assert result["valid_data"].loc[0, "name"] == " Alice "
    assert result["cleaning_log"].empty
    assert "Formatting" in result["warnings"]["warning_type"].values


def test_first_duplicate_is_retained_and_later_duplicate_quarantined(
    transformation_result, specification
):
    original = transformation_result["dataframe"].copy()
    transformation_result["dataframe"] = pd.concat(
        [original, original.iloc[[0]]],
        ignore_index=True,
    )

    result = ValidationEngine().validate(
        transformation_result,
        specification,
    )

    assert 0 in result["valid_data"].index
    assert 3 in result["rejected_data"].index
    assert 0 not in result["rejected_data"].index
    assert result["summary"]["total_records"] == 4
    assert result["summary"]["valid_records"] == 3
    assert result["summary"]["rejected_records"] == 1
