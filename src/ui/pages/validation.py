
import streamlit as st

from src.ui.components import render_header, render_panel


def render():
    render_header(
        "Data Validation",
        "Check transformed records and identify data quality issues.",
        eyebrow="WORKSPACE / 05 VALIDATION",
    )

    st.info(
        "Validation is a planned pipeline stage. It will check transformed "
        "data against the approved schema, identify invalid records and "
        "retain rejected records in quarantine with explanations."
    )

    st.markdown("### Planned Validation Capabilities")

    render_panel(
        "Schema Validation",
        "Check field names, data types and required-field constraints "
        "against the approved target schema.",
    )
    render_panel(
        "Record Validation",
        "Identify invalid, incomplete or unprocessable records.",
    )
    render_panel(
        "Quarantine",
        "Retain rejected records and their validation reasons instead "
        "of silently discarding them.",
    )
    render_panel(
        "Reconciliation",
        "Compare source, transformed, accepted and rejected record counts.",
    )