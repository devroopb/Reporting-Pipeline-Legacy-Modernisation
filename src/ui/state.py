
import streamlit as st


WORKSPACE_PAGES = [
    "Ingestion",
    "Data Profiling",
    "Schema Mapping",
    "Transformation",
    "Validation",
    "Database Migration",
]

STAGE_MILESTONES = {
    "Ingestion": ["file_selected", "ingestion_completed"],
    "Data Profiling": ["profile_generated", "results_reviewed"],
    "Schema Mapping": [
        "schema_prepared",
        "suggestions_generated",
        "mapping_approved",
    ],
    "Transformation": [
        "specification_selected",
        "transformation_completed",
    ],
    "Validation": ["validation_completed", "results_saved"],
    "Database Migration": [
        "connection_established",
        "migration_completed",
        "reconciliation_completed",
    ],
}

MILESTONE_LABELS = {
    "file_selected": "Source file selected",
    "ingestion_completed": "Ingestion completed",
    "profile_generated": "Profile generated",
    "results_reviewed": "Results reviewed",
    "schema_prepared": "Schema prepared",
    "suggestions_generated": "Suggestions generated (if used)",
    "mapping_approved": "Mapping approved",
    "specification_selected": "Specification selected",
    "transformation_completed": "Transformation completed",
    "validation_completed": "Validation completed",
    "results_saved": "Results saved",
    "connection_established": "Database connection established",
    "migration_completed": "Migration completed",
    "reconciliation_completed": "Reconciliation completed",
}

OPTIONAL_MILESTONES = {"suggestions_generated"}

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
    "stage_milestones": {},
    "autoscroll_target": None,
    "sidebar_scroll_target": None,
    "page_scroll_requested": False,
}


def initialise_state():
    for key, value in DEFAULT_STATE.items():
        if key not in st.session_state:
            st.session_state[key] = (
                value.copy() if isinstance(value, dict) else value
            )


def navigate_to(page):
    if st.session_state.get("current_page") != page:
        st.session_state["current_page"] = page
        st.session_state["page_scroll_requested"] = True

        if page in WORKSPACE_PAGES:
            st.session_state["sidebar_scroll_target"] = (
                f"{page}::stage"
            )


def set_stage_milestone(stage, milestone):
    milestones = st.session_state.setdefault("stage_milestones", {})
    completed = milestones.setdefault(stage, [])

    if milestone not in completed:
        completed.append(milestone)

    st.session_state["sidebar_scroll_target"] = (
        f"{stage}::{milestone}"
    )


def clear_stage_milestone(stage, milestone):
    completed = st.session_state.get(
        "stage_milestones", {}
    ).get(stage, [])

    if milestone in completed:
        completed.remove(milestone)


def get_stage_progress(stage):
    required = [
        item
        for item in STAGE_MILESTONES.get(stage, [])
        if item not in OPTIONAL_MILESTONES
    ]

    completed = st.session_state.get(
        "stage_milestones", {}
    ).get(stage, [])

    return (
        int(
            sum(item in completed for item in required)
            / len(required)
            * 100
        )
        if required else 0
    )


def request_autoscroll(target):
    st.session_state["autoscroll_target"] = target


def consume_autoscroll(target):
    if st.session_state.get("autoscroll_target") == target:
        st.session_state["autoscroll_target"] = None
        return True

    return False


def consume_page_scroll():
    if st.session_state.get("page_scroll_requested"):
        st.session_state["page_scroll_requested"] = False
        return True

    return False


def consume_sidebar_scroll():
    target = st.session_state.get("sidebar_scroll_target")
    st.session_state["sidebar_scroll_target"] = None
    return target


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
    st.session_state["stage_milestones"] = {}
    st.session_state["autoscroll_target"] = None
    st.session_state["sidebar_scroll_target"] = None
    st.session_state["page_scroll_requested"] = True

    for key in [
        "mapping_specification",
        "transformation_result",
        "active_transformation_specification",
        "transformation_specification_source",
        "ai_mapping_suggestions",
        "validation_result",
        "validation_saved_files",
        "ai_validation_analysis",
        "approved_ai_rule_ids",
        "approved_ai_rule_labels",
        "migration_result",
    ]:
        st.session_state.pop(key, None)


def invalidate_mapping_approval():
    st.session_state["mapping_approved"] = False
    st.session_state["approved_mapping_schema"] = None
    st.session_state.pop("mapping_specification", None)

    clear_stage_milestone(
        "Schema Mapping",
        "mapping_approved",
    )


def get_stage_status():
    milestones = st.session_state.get("stage_milestones", {})

    return {
        "Ingestion": (
            "ingestion_completed" in milestones.get("Ingestion", [])
        ),
        "Data Profiling": (
            "results_reviewed" in milestones.get("Data Profiling", [])
        ),
        "Schema Mapping": (
            "mapping_approved" in milestones.get("Schema Mapping", [])
        ),
        "Transformation": (
            "transformation_completed"
            in milestones.get("Transformation", [])
        ),
        "Validation": (
            "validation_completed" in milestones.get("Validation", [])
        ),
        "Database Migration": (
            "reconciliation_completed"
            in milestones.get("Database Migration", [])
        ),
    }