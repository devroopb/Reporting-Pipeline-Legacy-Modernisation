
import streamlit as st

from src.ui.styles import apply_styles
from src.ui.state import initialise_state
from src.ui.navigation import render_sidebar

from src.ui.pages import (
    overview,
    ingestion,
    profiling,
    mapping,
    transformation,
    validation,
    migration,
)


st.set_page_config(
    page_title="Reporting Pipeline | Legacy Modernisation",
    page_icon="🔄",
    layout="wide",
    initial_sidebar_state="expanded",
)

initialise_state()
apply_styles()
render_sidebar()

pages = {
    "Pipeline Overview": overview,
    "Ingestion": ingestion,
    "Data Profiling": profiling,
    "Schema Mapping": mapping,
    "Transformation": transformation,
    "Validation": validation,
    "Database Migration": migration,
}

pages.get(st.session_state["current_page"], overview).render()

st.divider()
st.caption(
    "Reporting Pipeline | Legacy Data Modernisation | Development Version"
)