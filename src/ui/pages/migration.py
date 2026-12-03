
import streamlit as st

from src.ui.components import render_header, render_panel


def render():
    render_header(
        "Database Migration",
        "Prepare validated datasets for transfer into modern database systems.",
        eyebrow="WORKSPACE / 06 DATABASE MIGRATION",
    )

    st.info(
        "Database migration is a planned stage. PostgreSQL integration "
        "will be introduced after transformation and validation "
        "are implemented and tested."
    )

    st.markdown("### Planned Migration Capabilities")

    render_panel(
        "Target Schema Preparation",
        "Create target tables using the approved field names, data types "
        "and constraints.",
    )
    render_panel(
        "Database Connectivity",
        "Establish configurable connections to supported target databases.",
    )
    render_panel(
        "Structured Data Loading",
        "Transfer validated records into their corresponding target tables.",
    )
    render_panel(
        "Migration Reporting",
        "Record migration outcomes, failures and reconciliation results.",
    )