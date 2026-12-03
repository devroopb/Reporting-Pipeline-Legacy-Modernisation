
import streamlit as st

from src.pipeline.core.ingestion_engine import IngestionEngine
from src.ui.components import (
    render_header,
    render_panel,
    render_section_label,
    render_next_stage_button,
)
from src.ui.state import clear_pipeline_results


def render():
    render_header(
        "Dataset Ingestion",
        "Import a legacy source dataset and capture its original structure and metadata.",
        eyebrow="WORKSPACE / 01 INGESTION",
    )

    st.markdown(
        """
        Select a source file to begin a pipeline run. The ingestion
        engine detects the file format and uses the appropriate modular
        connector to load the dataset.
        """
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

        if uploaded_file is not None:
            st.success(f"Selected: {uploaded_file.name}")
            st.caption(f"File size: {uploaded_file.size:,} bytes")

    with settings_col:
        st.markdown("### Ingestion Settings")

        missing_markers_input = st.text_input(
            "Additional missing-value markers",
            placeholder="?, N/A, Unknown",
            help=(
                "Comma-separated values treated as missing during "
                "profiling. The original uploaded data is not modified."
            ),
        )

        missing_markers = [
            marker.strip()
            for marker in missing_markers_input.split(",")
            if marker.strip()
        ]

        st.caption(
            "These settings affect profiling only. "
            "The raw source remains unchanged."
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

    if process_clicked and uploaded_file is not None:
        clear_pipeline_results()

        try:
            engine = IngestionEngine()

            with st.spinner(
                "Reading source file and generating dataset profile..."
            ):
                uploaded_file.seek(0)
                result = engine.ingest(
                    uploaded_file,
                    filename=uploaded_file.name,
                    missing_value_markers=missing_markers,
                )

            st.session_state["pipeline_result"] = result
            st.success("Ingestion completed successfully.")

        except Exception as error:
            st.error(f"Dataset ingestion failed: {error}")

    result = st.session_state.get("pipeline_result")

    if result:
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

        render_next_stage_button(
            "Continue to Data Profiling →",
            "Data Profiling",
        )