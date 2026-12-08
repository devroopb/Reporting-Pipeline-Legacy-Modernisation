
import json
import re

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.pipeline.mapping.ai_provider import GeminiMappingProvider
from src.pipeline.mapping.mapping_engine import MappingEngine
from src.pipeline.mapping.mapping_spec import MappingSpec

from src.ui.components import render_header, render_next_stage_button
from src.ui.state import (
    clear_stage_milestone,
    invalidate_mapping_approval,
    set_stage_milestone,
    request_autoscroll,
    consume_autoscroll,
    navigate_to,
)


DATA_TYPES = [
    "String",
    "Integer",
    "Float",
    "Decimal",
    "Boolean",
    "Date",
    "Datetime",
]


def scroll_to_continue_button():
    components.html(
        """
        <script>
            let attempts = 0;

            function scrollToButton() {
                const doc = window.parent.document;
                const button = [...doc.querySelectorAll(
                    '[data-testid="stButton"] button'
                )].find(button =>
                    button.innerText.trim() === "Continue to Transformation →"
                );

                if (button) {
                    button.scrollIntoView({
                        behavior: "smooth",
                        block: "center"
                    });
                } else if (++attempts < 30) {
                    setTimeout(scrollToButton, 150);
                }
            }

            setTimeout(scrollToButton, 250);
        </script>
        """,
        height=0,
    )


def clean_name(value):
    return (
        re.sub(r"[^a-zA-Z0-9]+", "_", str(value))
        .strip("_")
        .lower()
        or "field"
    )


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


def build_default_schema(dataframe, profile):
    columns = profile.get("columns", {})

    return pd.DataFrame([
        {
            "Old column": str(column),
            "New field": clean_name(column),
            "Data type": infer_type(dataframe[column]),
            "Nullable": (
                columns.get(str(column), {}).get("missing_values", 0) > 0
            ),
        }
        for column in dataframe.columns
    ])


def reset_mapping(dataframe, profile):
    st.session_state["schema_editor_data"] = build_default_schema(
        dataframe,
        profile,
    )
    st.session_state["schema_editor_version"] += 1
    st.session_state["mapping_result"] = None
    st.session_state["last_schema_editor_signature"] = None

    for key in ("ai_mapping_suggestions", "mapping_specification"):
        st.session_state.pop(key, None)

    clear_stage_milestone("Schema Mapping", "suggestions_generated")
    invalidate_mapping_approval()


def validate_schema(records):
    target_schema, errors, seen = [], [], set()

    for index, row in enumerate(records):
        old_column = row.get("Old column")
        new_field = row.get("New field")
        data_type = row.get("Data type")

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

        if new_field in seen:
            errors.append(
                f"Duplicate new field name: {new_field}"
            )
            continue

        seen.add(new_field)

        target_schema.append({
            "name": new_field,
            "data_type": str(data_type).lower(),
            "nullable": bool(row.get("Nullable")),
        })

    return target_schema, errors


def render_schema_mapping(result):
    dataframe = result["dataframe"]
    profile = result["profile"]
    source_name = result["metadata"].get(
        "source_name",
        "uploaded_dataset",
    )

    st.session_state.setdefault("ai_mapping_running", False)

    source_signature = json.dumps([
        (str(column), str(dataframe[column].dtype))
        for column in dataframe.columns
    ])

    if (
        st.session_state.get("schema_source_signature")
        != source_signature
    ):
        reset_mapping(dataframe, profile)
        st.session_state["schema_source_signature"] = source_signature
        set_stage_milestone("Schema Mapping", "schema_prepared")

    st.markdown("### Mapping Decisions")
    st.write(
        "Define how each source column should be named and structured "
        "in the new system. Gemini can suggest field names, but you "
        "control the final decisions."
    )
    st.caption(
        "Old column is taken from your uploaded dataset. Edit the new "
        "field name, data type and nullable setting manually, or generate "
        "suggestions with Gemini."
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
                options=DATA_TYPES,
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
    target_schema, errors = validate_schema(records)
    valid_schema = bool(target_schema) and not errors

    for error in errors:
        st.error(error)

    if not valid_schema:
        st.warning(
            "Correct the schema table before continuing."
        )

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

    st.session_state["last_schema_editor_signature"] = (
        current_signature
    )

    st.divider()

    # Run Gemini when the button callback has set the session-state flag.
    if st.session_state["ai_mapping_running"]:

        try:
            with st.spinner(
                "Gemini is analysing your columns and suggesting field names..."
            ):
                mapping_result = MappingEngine(
                    ai_provider=GeminiMappingProvider()
                ).suggest_mappings(dataframe, profile)

            suggestions = {
                item["source_column"]: item
                for item in mapping_result.get("mappings", [])
            }

            updated_rows = [
                {
                    **row,
                    "New field": suggestions.get(
                        row["Old column"],
                        {},
                    ).get(
                        "target_field",
                        row["New field"],
                    ),
                }
                for row in records
            ]

            st.session_state["schema_editor_data"] = pd.DataFrame(
                updated_rows
            )
            st.session_state["ai_mapping_suggestions"] = mapping_result
            st.session_state["mapping_result"] = None
            st.session_state["schema_editor_version"] += 1

            invalidate_mapping_approval()
            st.session_state.pop("mapping_specification", None)

            set_stage_milestone(
                "Schema Mapping",
                "suggestions_generated",
            )

            st.session_state["ai_mapping_running"] = False

            st.success(
                f"Gemini suggested {len(suggestions)} field names. "
                "Review the updated table."
            )
            st.rerun()

        except Exception as error:
            st.session_state["ai_mapping_running"] = False

            st.error(
                f"Gemini suggestions unavailable: {error}"
            )
            st.info(
                "You can continue manually. Edit the table and apply "
                "your mappings without Gemini."
            )

    else:
        automap_col, reset_col = st.columns(2)

        with automap_col:
            st.button(
                "Suggest field names with Gemini",
                type="primary",
                use_container_width=True,
                disabled=not valid_schema,
                on_click=lambda: st.session_state.update(
                    {"ai_mapping_running": True}
                ),
                key="suggest_field_names",
            )

        with reset_col:
            if st.button(
                "Reset suggestions",
                use_container_width=True,
            ):
                reset_mapping(dataframe, profile)
                st.rerun()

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
        disabled=(
            not valid_schema
            or st.session_state["ai_mapping_running"]
        ),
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

            st.session_state["mapping_result"] = validated
            st.session_state["mapping_approved"] = True
            st.session_state["approved_mapping_schema"] = (
                current_signature
            )
            st.session_state["mapping_specification"] = specification

            set_stage_milestone(
                "Schema Mapping",
                "mapping_approved",
            )
            request_autoscroll("mapping_actions")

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

        mapping_result = (
            st.session_state.get("mapping_result") or {}
        )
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
                "Download Mapping Specification",
                data=specification_json,
                file_name="mapping_specification.json",
                mime="application/json",
                use_container_width=True,
            )

        with continue_col:
            st.button(
                "Continue to Transformation →",
                type="primary",
                use_container_width=True,
                on_click=navigate_to,
                args=("Transformation",),
                key="continue_to_transformation",
            )

        if consume_autoscroll("mapping_actions"):
            scroll_to_continue_button()


def render():
    render_header(
        "Schema Mapping",
        "Define and approve how legacy fields should be represented "
        "in the new system.",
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
        return

    render_schema_mapping(result)