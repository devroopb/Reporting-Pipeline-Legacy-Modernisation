
import streamlit as st


WORKSPACE_PAGES = [
    "Ingestion",
    "Data Profiling",
    "Schema Mapping",
    "Transformation",
    "Validation",
    "Database Migration",
]

DEFAULT_STATE = {
    "current_page": "Pipeline Overview",
    "pipeline_result": None,
    "mapping_result": None,
    "mapping_editor_version": 0,
    "mapping_approved": False,
    "approved_mapping_schema": None,
    "schema_editor_data": None,
    "schema_source_signature": None,
    "schema_editor_version": 0,
    "mapping_specification": None,
    "last_schema_editor_signature": None,
}


def initialise_state():
    for key, value in DEFAULT_STATE.items():
        if key not in st.session_state:
            st.session_state[key] = value


def navigate_to(page):
    st.session_state["current_page"] = page


def clear_pipeline_results():
    st.session_state["pipeline_result"] = None
    st.session_state["mapping_result"] = None
    st.session_state["mapping_editor_version"] += 1
    st.session_state["mapping_approved"] = False
    st.session_state["approved_mapping_schema"] = None
    st.session_state["schema_editor_data"] = None
    st.session_state["schema_source_signature"] = None
    st.session_state["schema_editor_version"] += 1
    st.session_state["last_schema_editor_signature"] = None
    st.session_state.pop("mapping_specification", None)
    st.session_state.pop("transformation_result", None)


def invalidate_mapping_approval():
    st.session_state["mapping_approved"] = False
    st.session_state["approved_mapping_schema"] = None
    st.session_state.pop("mapping_specification", None)


def get_stage_status():
    has_ingestion = st.session_state.get("pipeline_result") is not None
    has_transformation = (
        st.session_state.get("transformation_result") is not None
    )

    return {
        "Ingestion": has_ingestion,
        "Data Profiling": has_ingestion,
        "Schema Mapping": st.session_state.get("mapping_approved", False),
        "Transformation": has_transformation,
        "Validation": False,
        "Database Migration": False,
    }