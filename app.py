
import streamlit as st

st.set_page_config(
    page_title="Reporting Pipeline Test",
    layout="wide",
)

st.title("Reporting Pipeline")
st.success("Streamlit started successfully!")

try:
    from src.ui.styles import apply_styles
    st.success("Styles imported")
except Exception as e:
    st.error(f"Styles import failed: {e}")

try:
    from src.ui.state import initialise_state
    st.success("State imported")
except Exception as e:
    st.error(f"State import failed: {e}")

try:
    from src.ui.navigation import render_sidebar
    st.success("Navigation imported")
except Exception as e:
    st.error(f"Navigation import failed: {e}")

try:
    from src.ui.pages import (
        overview,
        ingestion,
        profiling,
        mapping,
        transformation,
        validation,
        migration,
    )
    st.success("All page modules imported")
except Exception as e:
    st.error(f"Page imports failed: {e}")
