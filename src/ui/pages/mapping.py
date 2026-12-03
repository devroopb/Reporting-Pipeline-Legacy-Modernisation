
import json
import re

import pandas as pd
import streamlit as st

from src.pipeline.mapping.ai_provider import GeminiMappingProvider
from src.pipeline.mapping.mapping_engine import MappingEngine
from src.pipeline.mapping.mapping_spec import MappingSpec

from src.ui.components import (
    render_header,
    render_next_stage_button,
)
from src.ui.state import invalidate_mapping_approval


def render_schema_mapping(result):
    dataframe = result["dataframe"]
    profile = result["profile"]
    source_name = result["metadata"].get(
        "source_name",
        "uploaded_dataset",
    )

    data_types = [
        "String",
        "Integer",
        "Float",
        "Decimal",
        "Boolean",
        "Date",
        "Datetime",
    ]

    def infer_type(series):
        dtype = str(series.dtype).lower()

        if "bool" in dtype:
            return "Boolean"
        if "int" in dtype:
            return "Integer"
        if "float" in dtype:
            return "Float"
        if "datetime" in dtype:
            return "Datetime"

        return "String"

    def clean_name(value):
        value = re.sub(
            r"[^a-zA-Z0-9]+",
            "_",
            str(value),
        )
        return value.strip("_").lower() or "field"

    source_signature = json.dumps([
        (str(column), str(dataframe[column].dtype))
        for column in dataframe.columns
    ])

    # -----------------------------------------------------
    # Initialise schema editor when the source changes
    # -----------------------------------------------------

    if (
        st.session_state.get("schema_source_signature")
        != source_signature
    ):
        rows = []

        for column in dataframe.columns:
            details = profile.get(
                "columns",
                {},
            ).get(str(column), {})

            rows.append({
                "Old column": str(column),
                "New field": clean_name(column),
                "Data type": infer_type(dataframe[column]),
                "Nullable": details.get("missing_values", 0) > 0,
            })

        st.session_state["schema_editor_data"] = pd.DataFrame(rows)
        st.session_state["schema_source_signature"] = source_signature
        st.session_state["schema_editor_version"] += 1
        st.session_state["mapping_result"] = None
        st.session_state.pop("ai_mapping_suggestions", None)
        st.session_state.pop("mapping_specification", None)

        invalidate_mapping_approval()

        st.session_state["last_schema_editor_signature"] = None

    # -----------------------------------------------------
    # Mapping editor
    # -----------------------------------------------------

    st.markdown("### Mapping Decisions")

    st.write(
        "Define how each source column should be named and structured "
        "in the new system. Gemini can suggest field names, but you "
        "control the final decisions."
    )

    st.caption(
        "Old column is taken from your uploaded dataset. You can either "
        "manually edit the new field name, data type and nullable setting "
        "or generate suggestions with Gemini using the button below."
    )

    editor_key = (
        f"schema_mapping_editor_"
        f"{st.session_state['schema_editor_version']}"
    )

    edited_schema = st.data_editor(
        st.session_state["schema_editor_data"],
        key=editor_key,
        use_container_width=True,
        hide_index=True,
        num_rows="fixed",
        disabled=["Old column"],
        column_config={
            "Old column": st.column_config.TextColumn(
                "Old column",
                help="Original column name in the uploaded dataset.",
            ),
            "New field": st.column_config.TextColumn(
                "New field",
                required=True,
                help="Name to use in the new system.",
            ),
            "Data type": st.column_config.SelectboxColumn(
                "Data type",
                options=data_types,
                required=True,
            ),
            "Nullable": st.column_config.CheckboxColumn(
                "Nullable",
                help="Can this field contain empty values?",
            ),
        },
    )

    st.session_state["schema_editor_data"] = edited_schema.copy()

    records = edited_schema.to_dict(orient="records")

    # -----------------------------------------------------
    # Target schema validation
    # -----------------------------------------------------

    target_schema = []
    errors = []
    seen_names = set()

    for index, row in enumerate(records):
        old_column = row.get("Old column")
        new_field = row.get("New field")
        data_type = row.get("Data type")
        nullable = row.get("Nullable")

        if (
            pd.isna(old_column)
            or pd.isna(new_field)
            or pd.isna(data_type)
        ):
            errors.append(
                f"Row {index + 1} has missing information."
            )
            continue

        new_field = str(new_field).strip()

        if not new_field:
            errors.append(
                f"Row {index + 1} needs a new field name."
            )
            continue

        if new_field in seen_names:
            errors.append(
                f"Duplicate new field name: {new_field}"
            )
            continue

        seen_names.add(new_field)

        target_schema.append({
            "name": new_field,
            "data_type": str(data_type).lower(),
            "nullable": bool(nullable),
        })

    valid_schema = bool(target_schema) and not errors

    for error in errors:
        st.error(error)

    current_signature = json.dumps(
        records,
        sort_keys=True,
        default=str,
    )

    previous_signature = st.session_state.get(
        "last_schema_editor_signature"
    )

    if (
        previous_signature is not None
        and previous_signature != current_signature
    ):
        invalidate_mapping_approval()
        st.session_state.pop("mapping_specification", None)

    st.session_state["last_schema_editor_signature"] = current_signature

    if not valid_schema:
        st.warning(
            "Correct the schema table before continuing."
        )

    # -----------------------------------------------------
    # Gemini suggestions and reset
    # -----------------------------------------------------

    st.divider()

    automap_col, reset_col = st.columns(2)

    with automap_col:
        automap_clicked = st.button(
            "Suggest field names with Gemini",
            type="primary",
            use_container_width=True,
            disabled=not valid_schema,
        )

    with reset_col:
        reset_clicked = st.button(
            "Reset suggestions",
            use_container_width=True,
        )

    if reset_clicked:
        rows = []

        for column in dataframe.columns:
            details = profile.get(
                "columns",
                {},
            ).get(str(column), {})

            rows.append({
                "Old column": str(column),
                "New field": clean_name(column),
                "Data type": infer_type(dataframe[column]),
                "Nullable": details.get("missing_values", 0) > 0,
            })

        st.session_state["schema_editor_data"] = pd.DataFrame(rows)
        st.session_state["schema_editor_version"] += 1

        st.session_state["mapping_result"] = None
        st.session_state.pop("ai_mapping_suggestions", None)
        st.session_state.pop("mapping_specification", None)

        invalidate_mapping_approval()

        st.session_state["last_schema_editor_signature"] = None

        st.rerun()

    if automap_clicked and valid_schema:
        try:
            with st.spinner(
                "Gemini is analysing your columns and suggesting field names..."
            ):
                provider = GeminiMappingProvider()
                engine = MappingEngine(ai_provider=provider)

                mapping_result = engine.suggest_mappings(
                    dataframe,
                    profile,
                )

            suggestions = {
                item["source_column"]: item
                for item in mapping_result.get("mappings", [])
            }

            updated_rows = []

            for row in records:
                updated = dict(row)
                suggestion = suggestions.get(
                    updated["Old column"]
                )

                if suggestion:
                    updated["New field"] = suggestion["target_field"]

                updated_rows.append(updated)

            st.session_state["schema_editor_data"] = pd.DataFrame(
                updated_rows
            )

            st.session_state["ai_mapping_suggestions"] = mapping_result
            st.session_state["mapping_result"] = None
            st.session_state["schema_editor_version"] += 1

            invalidate_mapping_approval()
            st.session_state.pop("mapping_specification", None)

            st.success(
                f"Gemini suggested {len(suggestions)} field names. "
                "Review the updated table."
            )

            st.rerun()

        except Exception as error:
            st.error(
                f"Gemini suggestions unavailable: {error}"
            )
            st.info(
                "You can continue manually. Edit the table and apply "
                "your mappings without Gemini."
            )

    # -----------------------------------------------------
    # AI suggestions and explanations
    # -----------------------------------------------------

    ai_suggestions = st.session_state.get(
        "ai_mapping_suggestions"
    )

    if ai_suggestions and ai_suggestions.get("mappings"):
        with st.expander(
            "View AI suggestions and explanations"
        ):
            st.dataframe(
                pd.DataFrame(ai_suggestions["mappings"]),
                use_container_width=True,
                hide_index=True,
            )

    # -----------------------------------------------------
    # Apply, validate and automatically generate specification
    # -----------------------------------------------------

    st.divider()

    st.markdown("### Approve Mapping Decisions")

    st.write(
        "Apply your mapping decisions and validate them against "
        "the proposed target schema. A reusable mapping specification "
        "will be generated automatically when validation succeeds."
    )

    if st.button(
        "Apply & Validate Mapping",
        type="primary",
        use_container_width=True,
        disabled=not valid_schema,
        key="apply_validate_mapping",
    ):
        try:
            manual_entries = [
                {
                    "source_column": str(row["Old column"]),
                    "target_field": str(row["New field"]).strip(),
                }
                for row in records
                if not pd.isna(row.get("Old column"))
                and not pd.isna(row.get("New field"))
            ]

            with st.spinner(
                "Applying mappings and generating specification..."
            ):
                validated = MappingEngine().apply_manual_mapping(
                    dataframe,
                    target_schema,
                    manual_entries,
                )

                specification = MappingSpec.create(
                    source_name,
                    [str(column) for column in dataframe.columns],
                    target_schema,
                    validated.get("mappings", []),
                )

            # Store results only after both operations succeed
            st.session_state["mapping_result"] = validated
            st.session_state["mapping_approved"] = True
            st.session_state["approved_mapping_schema"] = current_signature
            st.session_state["mapping_specification"] = specification

            st.success(
                "Mapping successfully applied and validated. "
                "Your mapping specification is ready."
            )

            st.rerun()

        except Exception as error:
            invalidate_mapping_approval()
            st.session_state.pop("mapping_specification", None)

            st.error(
                f"Mapping validation failed: {error}"
            )

    # -----------------------------------------------------
    # Approval status
    # -----------------------------------------------------

    mapping_is_approved = (
        st.session_state.get("mapping_approved", False)
        and st.session_state.get("approved_mapping_schema")
        == current_signature
    )

    if (
        st.session_state.get("mapping_approved", False)
        and not mapping_is_approved
    ):
        st.warning(
            "The mapping table has changed since it was approved. "
            "Apply and validate it again before continuing."
        )

    # -----------------------------------------------------
    # Approved mapping actions
    # -----------------------------------------------------

    specification = (
        st.session_state.get("mapping_specification")
        if mapping_is_approved
        else None
    )

    if mapping_is_approved and specification:
        st.divider()

        st.success(
            "Mapping approved — specification generated successfully."
        )

        mapping_result = st.session_state.get(
            "mapping_result",
            {},
        ) or {}

        unmapped_columns = mapping_result.get(
            "unmapped_source_columns",
            [],
        )

        if unmapped_columns:
            with st.expander("View unmapped source columns"):
                st.write(unmapped_columns)

        specification_json = json.dumps(
            specification,
            indent=2,
            ensure_ascii=False,
            default=str,
        )

        download_col, continue_col = st.columns(2)

        with download_col:
            st.download_button(
                label="Download Mapping Specification",
                data=specification_json,
                file_name="mapping_specification.json",
                mime="application/json",
                use_container_width=True,
            )

        with continue_col:
            render_next_stage_button(
                "Continue to Transformation →",
                "Transformation",
            )


def render():
    render_header(
        "Schema Mapping",
        "Define and approve how legacy fields should be represented in the new system.",
        eyebrow="WORKSPACE / 03 SCHEMA MAPPING",
    )

    result = st.session_state.get("pipeline_result")

    if not result:
        st.info(
            "Ingest a dataset before defining its target schema."
        )

        render_next_stage_button(
            "Go to Ingestion →",
            "Ingestion",
        )
    else:
        render_schema_mapping(result)