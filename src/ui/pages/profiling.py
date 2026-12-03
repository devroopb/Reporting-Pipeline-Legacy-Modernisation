
import streamlit as st

from src.ui.components import (
    render_header,
    render_section_label,
    render_profile_results,
    render_dataset_explorer,
    render_next_stage_button,
)


def render():
    render_header(
        "Data Profiling",
        "Inspect the source dataset and understand its structure and quality.",
        eyebrow="WORKSPACE / 02 DATA PROFILING",
    )

    result = st.session_state.get("pipeline_result")

    if not result:
        st.info(
            "No dataset has been ingested yet. Start a new pipeline run "
            "before accessing profiling results."
        )
        render_next_stage_button("Start New Pipeline Run →", "Ingestion")
        return

    dataframe = result["dataframe"]
    profile = result["profile"]

    render_section_label("SOURCE DATASET")
    st.markdown(
        f"**{result['metadata'].get('source_name', 'Unknown')}**"
    )
    st.caption(
        f"{len(dataframe):,} records | {len(dataframe.columns):,} columns"
    )

    render_profile_results(profile)

    st.divider()
    st.markdown("### Dataset Explorer")
    render_dataset_explorer(dataframe, profile)

    st.divider()
    render_next_stage_button(
        "Continue to Schema Mapping →",
        "Schema Mapping",
    )