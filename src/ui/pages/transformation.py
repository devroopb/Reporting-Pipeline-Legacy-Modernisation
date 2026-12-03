
import json
import streamlit as st

from src.pipeline.mapping.mapping_spec import MappingSpec
from src.ui.components import render_header, render_next_stage_button


def render():
    render_header(
        "Data Transformation",
        "Apply approved mapping specifications to standardise legacy records.",
        eyebrow="WORKSPACE / 04 TRANSFORMATION",
    )

    st.markdown(
        """
        Transformation will convert the ingested source dataset into
        the approved target structure. It will use the mapping
        specification created during schema mapping or one supplied
        by the user.
        """
    )

    specification = st.session_state.get("mapping_specification")

    if not specification:
        st.warning(
            "An approved mapping specification is required before "
            "transformation can proceed."
        )

        st.markdown("### Required input")
        st.write(
            "Complete Schema Mapping and prepare an approved mapping "
            "specification, or upload an existing specification."
        )

        uploaded_specification = st.file_uploader(
            "Upload mapping specification (.json)",
            type=["json"],
            key="transformation_mapping_upload",
        )

        if uploaded_specification is not None:
            try:
                uploaded_json = json.load(uploaded_specification)
                MappingSpec.validate(uploaded_json)
                st.session_state["mapping_specification"] = uploaded_json
                st.success("Mapping specification loaded successfully.")
                st.rerun()
            except Exception as error:
                st.error(f"Invalid mapping specification: {error}")

        render_next_stage_button("Go to Schema Mapping →", "Schema Mapping")

    else:
        st.success("Mapping specification available.")

        source = specification.get("source", {})
        detail_col1, detail_col2 = st.columns(2)

        detail_col1.metric("Source Columns", len(source.get("columns", [])))
        detail_col2.metric(
            "Approved Mappings",
            len(specification.get("mappings", [])),
        )

        st.markdown("#### Mapping Specification")
        st.json(specification)

        st.info(
            "The transformation engine has not yet been implemented. "
            "This page currently handles specification selection and inspection only."
        )