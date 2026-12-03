import json

import streamlit as st

from src.pipeline.mapping.mapping_spec import MappingSpec
from src.ui.components import render_header, render_next_stage_button


def render():
    render_header(
        "Data Transformation",
        "Apply approved mapping specifications to prepare legacy datasets for a target structure.",
        eyebrow="WORKSPACE / 04 TRANSFORMATION",
    )

    st.write(
        "Choose an approved specification from the previous stage or "
        "upload one generated during an earlier pipeline run."
    )

    # -----------------------------------------------------
    # Two ways to provide a mapping specification
    # -----------------------------------------------------

    left_col, right_col = st.columns(2, gap="large")

    with left_col:
        st.markdown("### Continue from Schema Mapping")

        existing_specification = st.session_state.get(
            "mapping_specification"
        )

        mapping_is_approved = st.session_state.get(
            "mapping_approved",
            False,
        )

        if existing_specification and mapping_is_approved:
            st.success("Approved mapping specification available.")

            if st.button(
                "Continue with Approved Mapping →",
                type="primary",
                use_container_width=True,
                key="continue_approved_mapping",
            ):
                st.session_state["active_transformation_specification"] = (
                    existing_specification
                )
                st.session_state["transformation_specification_source"] = (
                    "Schema Mapping"
                )
                st.session_state.pop("transformation_result", None)

                st.rerun()
        else:
            st.info(
                "No approved specification is available from the "
                "current pipeline run."
            )

            render_next_stage_button(
                "Return to Schema Mapping →",
                "Schema Mapping",
            )

    with right_col:
        st.markdown("### Upload an Existing Specification")

        st.write(
            "Use a mapping specification saved from a previous "
            "pipeline run."
        )

        uploaded_file = st.file_uploader(
            "Mapping specification (.json)",
            type=["json"],
            accept_multiple_files=False,
            key="existing_mapping_specification_upload",
        )

        if uploaded_file is not None:
            try:
                uploaded_specification = json.load(uploaded_file)
                MappingSpec.validate(uploaded_specification)

                st.success("Uploaded specification is valid.")

                if st.button(
                    "Use Uploaded Specification →",
                    type="primary",
                    use_container_width=True,
                    key="use_uploaded_mapping_specification",
                ):
                    st.session_state[
                        "active_transformation_specification"
                    ] = uploaded_specification

                    st.session_state[
                        "transformation_specification_source"
                    ] = "Uploaded JSON"

                    st.session_state.pop("transformation_result", None)

                    st.rerun()

            except Exception as error:
                st.error(
                    f"Could not load mapping specification: {error}"
                )

    # -----------------------------------------------------
    # Selected specification
    # -----------------------------------------------------

    specification = st.session_state.get(
        "active_transformation_specification"
    )

    if not specification:
        st.divider()
        st.info(
            "Select a specification using either option above "
            "to continue."
        )
        return

    st.divider()
    st.markdown("### Selected Mapping Specification")

    st.caption(
        "Source: "
        + st.session_state.get(
            "transformation_specification_source",
            "Unknown",
        )
    )

    source_columns = specification.get("source_columns", [])
    mappings = specification.get("mappings", [])
    target_schema = specification.get("target_schema", [])

    metric1, metric2, metric3 = st.columns(3)

    metric1.metric("Source Columns", len(source_columns))
    metric2.metric("Approved Mappings", len(mappings))
    metric3.metric("Target Fields", len(target_schema))

    if mappings:
        with st.expander("View approved field mappings", expanded=True):
            st.dataframe(
                mappings,
                use_container_width=True,
                hide_index=True,
            )

    if target_schema:
        with st.expander("View target schema"):
            st.dataframe(
                target_schema,
                use_container_width=True,
                hide_index=True,
            )

    with st.expander("View complete JSON specification"):
        st.json(specification)

    # -----------------------------------------------------
    # Transformation engine
    # -----------------------------------------------------

    st.divider()
    st.markdown("### Run Transformation")

    st.info(
        "The transformation engine will apply the selected mapping "
        "specification to the ingested dataset. Conversion issues and "
        "unmapped source columns will be reported rather than silently "
        "discarded."
    )

    st.caption(
        "The engine requires the original ingested dataset to be "
        "available in the current pipeline run."
    )

    if st.session_state.get("pipeline_result") is None:
        st.warning(
            "No source dataset is loaded. Start a pipeline run and "
            "ingest a dataset before running transformation."
        )

        render_next_stage_button(
            "Go to Ingestion →",
            "Ingestion",
        )

    else:
        if st.button(
            "Run Data Transformation",
            type="primary",
            use_container_width=True,
            key="run_data_transformation",
        ):
            try:
                from src.pipeline.transformation.transformation_engine import (
                    TransformationEngine,
                )

                source_dataframe = st.session_state[
                    "pipeline_result"
                ]["dataframe"]

                engine = TransformationEngine()

                with st.spinner(
                    "Applying mappings and converting data types..."
                ):
                    transformation_result = engine.transform(
                        source_dataframe,
                        specification,
                    )

                st.session_state["transformation_result"] = (
                    transformation_result
                )

                st.success("Transformation completed.")

                st.rerun()

            except Exception as error:
                st.error(f"Transformation failed: {error}")

    # -----------------------------------------------------
    # Transformation results
    # -----------------------------------------------------

    transformation_result = st.session_state.get(
        "transformation_result"
    )

    if transformation_result:
        st.divider()
        st.markdown("### Transformation Results")

        output_dataframe = transformation_result["dataframe"]
        summary = transformation_result["summary"]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Output Records",
            f"{summary['record_count']:,}",
        )

        col2.metric(
            "Output Columns",
            f"{summary['column_count']:,}",
        )

        col3.metric(
            "Conversion Issues",
            f"{summary['conversion_error_count']:,}",
        )

        st.dataframe(
            output_dataframe.head(100),
            use_container_width=True,
            hide_index=True,
        )

        if summary["conversion_error_count"]:
            with st.expander("View transformation issues"):
                st.dataframe(
                    transformation_result["errors"],
                    use_container_width=True,
                    hide_index=True,
                )

        if transformation_result["unmapped_source_columns"]:
            with st.expander("View unmapped source columns"):
                st.write(
                    transformation_result[
                        "unmapped_source_columns"
                    ]
                )

        # -------------------------------------------------
        # Download transformed data
        # -------------------------------------------------

        csv_data = output_dataframe.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "Download transformed dataset (.csv)",
            data=csv_data,
            file_name="transformed_dataset.csv",
            mime="text/csv",
            use_container_width=True,
        )

        if transformation_result["unmapped_source_data"].shape[1] > 0:
            unmapped_csv = (
                transformation_result["unmapped_source_data"]
                .to_csv(index=False)
                .encode("utf-8")
            )

            st.download_button(
                "Download unmapped source data (.csv)",
                data=unmapped_csv,
                file_name="unmapped_source_data.csv",
                mime="text/csv",
                use_container_width=True,
            )

        # -------------------------------------------------
        # Continue to Validation
        # -------------------------------------------------

        st.divider()
        st.markdown("### Next Stage")

        st.success(
            "Transformation is complete. Your transformed dataset "
            "is ready for validation."
        )

        render_next_stage_button(
            "Continue to Validation →",
            "Validation",
        )