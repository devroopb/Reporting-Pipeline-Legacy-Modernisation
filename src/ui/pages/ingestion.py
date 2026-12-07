import streamlit as st
import streamlit.components.v1 as components

from src.pipeline.core.ingestion_engine import IngestionEngine
from src.pipeline.core.boundary_checks import BoundaryCheckError
from src.ui.components import (
    render_header,
    render_panel,
    render_section_label,
    render_next_stage_button,
)
from src.ui.state import (
    clear_pipeline_results,
    set_stage_milestone,
    request_autoscroll,
    consume_autoscroll,
)


def scroll_to_ingestion_button():
    components.html(
        """
        <script>
            let attempts = 0;
            function scrollToButton() {
                const doc = window.parent.document;
                const button = [...doc.querySelectorAll(
                    '[data-testid="stButton"] button'
                )].find(b => b.innerText.trim() === "Run Ingestion");
                if (button) {
                    button.scrollIntoView({behavior: "smooth", block: "center"});
                } else if (++attempts < 25) {
                    setTimeout(scrollToButton, 150);
                }
            }
            setTimeout(scrollToButton, 200);
        </script>
        """,
        height=0,
    )


def _render_boundary_check(report):
    st.markdown("### Quick Ingestion Checks")
    if report.get("status") == "passed":
        st.success(
            "The ingestion boundary check passed. Dataset structure and "
            "basic source contracts are valid."
        )
    else:
        st.error("The ingestion boundary check failed.")

    col1, col2, col3 = st.columns(3)
    col1.metric("Rows checked", f"{report.get('row_count', 0):,}")
    col2.metric("Columns checked", f"{report.get('column_count', 0):,}")
    col3.metric("Warnings", f"{report.get('warning_count', 0):,}")

    warnings = report.get("warnings", [])
    if warnings:
        with st.expander("Review ingestion warnings", expanded=True):
            for warning in warnings:
                st.warning(warning)
    else:
        st.caption("No structural or high-null-rate warnings were identified.")

    with st.expander("Column types and null rates"):
        import pandas as pd

        details = pd.DataFrame([
            {
                "Column": column,
                "Inferred type": report.get("dtypes", {}).get(column, "unknown"),
                "Null rate": report.get("null_rates", {}).get(column, 0.0),
            }
            for column in report.get("columns", [])
        ])
        st.dataframe(details, use_container_width=True, hide_index=True)


def render():
    render_header(
        "Dataset Ingestion",
        "Import a legacy source dataset and capture its original structure and metadata.",
        eyebrow="WORKSPACE / 01 INGESTION",
    )

    st.markdown(
        "Select a source file to begin a pipeline run. The ingestion engine "
        "detects the file format, performs quick structural checks, and then "
        "generates the dataset profile."
    )
    st.info(
        "Supported formats: CSV, TSV, TXT, XLSX, XLS, XLSM, JSON, JSONL, "
        "XML, LOG, GZ, DAT, PARQUET, DBF"
    )

    upload_col, settings_col = st.columns([1.7, 1])

    with upload_col:
        st.markdown("### Source Dataset")
        uploaded_file = st.file_uploader(
            "Upload legacy dataset",
            type=[
                "csv", "tsv", "txt", "xlsx", "xls", "xlsm",
                "json", "jsonl", "xml", "log", "gz",
                "dat", "parquet", "dbf",
            ],
            help="Upload a legacy dataset for automatic ingestion and profiling.",
        )

        if uploaded_file:
            set_stage_milestone("Ingestion", "file_selected")
            st.success(f"Selected: {uploaded_file.name}")
            st.caption(f"File size: {uploaded_file.size:,} bytes")
            upload_signature = (
                uploaded_file.name,
                uploaded_file.size,
                getattr(uploaded_file, "file_id", None),
            )
            if st.session_state.get("last_upload_autoscroll") != upload_signature:
                st.session_state["last_upload_autoscroll"] = upload_signature
                request_autoscroll("run_ingestion")
        else:
            st.session_state.pop("last_upload_autoscroll", None)

    with settings_col:
        st.markdown("### Ingestion Settings")
        missing_markers_input = st.text_input(
            "Additional missing-value markers",
            placeholder="?, N/A, Unknown",
            help=(
                "Comma-separated values treated as missing during profiling. "
                "The original uploaded data is not modified."
            ),
        )
        missing_markers = [
            marker.strip()
            for marker in missing_markers_input.split(",")
            if marker.strip()
        ]
        st.caption(
            "These settings affect profiling only. The raw source remains unchanged."
        )

    st.divider()
    process_col, reset_col = st.columns([3, 2])
    with process_col:
        process_clicked = st.button(
            "Run Ingestion",
            type="primary",
            disabled=uploaded_file is None,
            use_container_width=True,
        )
    with reset_col:
        st.button(
            "Clear Results",
            use_container_width=True,
            on_click=clear_pipeline_results,
        )

    if consume_autoscroll("run_ingestion"):
        scroll_to_ingestion_button()

    if process_clicked and uploaded_file:
        clear_pipeline_results()
        try:
            engine = IngestionEngine()
            with st.spinner("Checking source structure and generating dataset profile..."):
                uploaded_file.seek(0)
                result = engine.ingest(
                    uploaded_file,
                    filename=uploaded_file.name,
                    missing_value_markers=missing_markers,
                )

            st.session_state["pipeline_result"] = result
            set_stage_milestone("Ingestion", "file_selected")
            set_stage_milestone("Ingestion", "ingestion_completed")
            set_stage_milestone("Data Profiling", "profile_generated")
            request_autoscroll("Data Profiling")
            st.success("Ingestion completed successfully.")

        except BoundaryCheckError as error:
            st.error(f"Source failed the quick ingestion check: {error}")
            if error.report:
                _render_boundary_check(error.report)
        except Exception as error:
            st.error(f"Dataset ingestion failed: {error}")

    result = st.session_state.get("pipeline_result")
    if not result:
        return

    metadata = result["metadata"]
    dataframe = result["dataframe"]

    st.divider()
    render_section_label("INGESTION RESULTS")
    source_col, details_col = st.columns(2)

    with source_col:
        render_panel(
            "Source File",
            metadata.get("source_name", "Unknown"),
            [
                f"Format: {metadata.get('source_format', 'Unknown')}",
                f"Source type: {metadata.get('source_kind', 'Unknown')}",
                f"Encoding: {metadata.get('encoding', 'Not applicable')}",
            ],
        )

    with details_col:
        render_panel(
            "Ingestion Details",
            f"{metadata.get('file_size_bytes', 0):,} bytes",
            [
                f"Records: {metadata.get('record_count', len(dataframe)):,}",
                f"Columns: {metadata.get('column_count', len(dataframe.columns)):,}",
                f"Ingested UTC: {metadata.get('ingested_at_utc', 'Unknown')}",
            ],
        )

    boundary_report = result.get("boundary_check")
    if boundary_report:
        st.divider()
        _render_boundary_check(boundary_report)

    render_next_stage_button("Continue to Data Profiling →", "Data Profiling")
