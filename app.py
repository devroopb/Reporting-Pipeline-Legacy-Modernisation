
import pandas as pd
import streamlit as st

from src.pipeline.core.ingestion_engine import IngestionEngine


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Reporting Pipeline | Legacy Modernisation",
    page_icon="🔄",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =========================================================
# SESSION STATE
# =========================================================

if "current_page" not in st.session_state:
    st.session_state["current_page"] = "Pipeline Overview"

if "pipeline_result" not in st.session_state:
    st.session_state["pipeline_result"] = None


def go_to_new_pipeline():
    """Navigate to the ingestion page through a widget callback."""
    st.session_state["current_page"] = "Start New Pipeline Run"


def clear_pipeline_results():
    st.session_state["pipeline_result"] = None


# =========================================================
# VISUAL THEME
# =========================================================

st.markdown(
    """
    <style>
    .stApp {
        background-color: #F3F2EF;
        color: #263746;
    }

    [data-testid="stHeader"] {
        background-color: transparent;
    }

    [data-testid="stSidebar"] {
        background-color: #123B5D;
        border-right: 1px solid #0D304D;
    }

    [data-testid="stSidebar"] * {
        color: #FFFFFF;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        color: #E6EEF5;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
        color: #FFFFFF;
    }

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
        color: #DCEAF5;
        font-size: 13px;
        letter-spacing: 1px;
    }

    .brand-header {
        background: linear-gradient(110deg, #123B5D, #0A66C2);
        padding: 28px 32px;
        border-radius: 12px;
        margin-bottom: 25px;
        color: white;
    }

    .brand-header h1 {
        color: white !important;
        font-size: 30px;
        margin-bottom: 5px;
    }

    .brand-header p {
        color: #DCEAF5;
        font-size: 14px;
        margin-bottom: 0;
    }

    .section-label {
        color: #0A66C2;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 1.5px;
        text-transform: uppercase;
        margin-bottom: 5px;
    }

    .panel {
        background: #FFFFFF;
        border: 1px solid #DFE3E8;
        border-radius: 10px;
        padding: 20px;
        margin-bottom: 15px;
        height: 100%;
    }

    .panel-title {
        color: #123B5D;
        font-size: 18px;
        font-weight: 650;
        margin-bottom: 7px;
    }

    .muted {
        color: #667788;
        font-size: 13px;
        line-height: 1.6;
    }

    .stage {
        background: #FFFFFF;
        border: 1px solid #DFE3E8;
        border-radius: 9px;
        padding: 15px;
        min-height: 105px;
        margin-bottom: 12px;
    }

    .stage-active {
        border-left: 4px solid #0A66C2;
        background: #EDF5FC;
    }

    .stage-pending {
        opacity: 0.85;
    }

    .stage-name {
        font-weight: 650;
        color: #123B5D;
        font-size: 14px;
        margin-top: 5px;
    }

    .stage-status {
        color: #667788;
        font-size: 12px;
        margin-top: 5px;
    }

    div.stButton > button {
        border-radius: 7px;
        border: 1px solid #C9D4DE;
        color: #123B5D;
        background-color: #FFFFFF;
        font-weight: 600;
        min-height: 42px;
    }

    div.stButton > button:hover {
        border-color: #0A66C2;
        color: #0A66C2;
        background-color: #F5F9FD;
    }

    div.stButton > button[kind="primary"] {
        background-color: #0A66C2;
        border-color: #0A66C2;
        color: white;
    }

    div.stButton > button[kind="primary"]:hover {
        background-color: #004182;
        border-color: #004182;
        color: white;
    }

    [data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #DFE3E8;
        padding: 15px;
        border-radius: 9px;
    }

    [data-testid="stMetricLabel"] {
        color: #667788;
    }

    [data-testid="stMetricValue"] {
        color: #123B5D;
    }

    [data-testid="stExpander"] {
        background: #FFFFFF;
        border: 1px solid #DFE3E8;
        border-radius: 8px;
    }

    [data-testid="stDataFrame"] {
        border: 1px solid #DFE3E8;
        border-radius: 8px;
    }

    [data-testid="stFileUploader"] {
        background: #FFFFFF;
        border: 1px solid #DFE3E8;
        border-radius: 9px;
        padding: 12px;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 12px;
    }

    .stTabs [data-baseweb="tab"] {
        color: #536779;
    }

    .stTabs [aria-selected="true"] {
        color: #0A66C2 !important;
    }

    hr {
        border-color: #DFE3E8;
    }

    footer {
        visibility: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# SHARED COMPONENTS
# =========================================================

def render_header(title, subtitle, eyebrow="DATA ENGINEERING WORKSPACE"):
    st.markdown(
        f"""
        <div class="brand-header">
            <div style="font-size: 11px; letter-spacing: 2px;
                        font-weight: 700; margin-bottom: 12px;">
                {eyebrow}
            </div>
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_label(label):
    st.markdown(
        f'<div class="section-label">{label}</div>',
        unsafe_allow_html=True,
    )


def render_panel(title, description, details=None):
    detail_html = ""

    if details:
        detail_html = "".join(
            f'<p class="muted">{item}</p>'
            for item in details
        )

    st.markdown(
        f"""
        <div class="panel">
            <div class="panel-title">{title}</div>
            <p class="muted">{description}</p>
            {detail_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_profile_results(profile):
    """Render the column-level profile returned by DataProfiler."""

    if not isinstance(profile, dict):
        st.write(profile)
        return

    total_missing = sum(
        details.get("missing_values", 0)
        for details in profile.get("columns", {}).values()
    )

    metric1, metric2, metric3, metric4 = st.columns(4)

    metric1.metric(
        "Total Records",
        f"{profile.get('record_count', 0):,}",
    )

    metric2.metric(
        "Total Columns",
        f"{profile.get('column_count', 0):,}",
    )

    metric3.metric(
        "Duplicate Rows",
        f"{profile.get('duplicate_rows', 0):,}",
    )

    metric4.metric(
        "Missing Values",
        f"{total_missing:,}",
    )

    st.markdown("### Column-Level Profiling")

    for column, details in profile.get("columns", {}).items():

        with st.expander(str(column)):

            detail_col1, detail_col2, detail_col3 = st.columns(3)

            detail_col1.metric(
                "Data Type",
                details.get("data_type", "Unknown"),
            )

            detail_col2.metric(
                "Missing Values",
                f"{details.get('missing_values', 0):,}",
            )

            detail_col3.metric(
                "Unique Values",
                f"{details.get('unique_values', 0):,}",
            )

            st.write("**Missing Percentage:**",
                     f"{details.get('missing_percentage', 0)}%")

            st.write(
                "**Sample Values:**",
                details.get("sample_values", []),
            )

            if details.get("statistics"):
                st.markdown("**Numeric Statistics**")
                st.json(details["statistics"])


def render_pipeline_result(result):

    dataframe = result["dataframe"]
    metadata = result["metadata"]
    profile = result["profile"]

    st.success("Ingestion and profiling completed successfully.")

    total_missing = sum(
        details.get("missing_values", 0)
        for details in profile.get("columns", {}).values()
    )

    metric_columns = st.columns(4)

    metric_columns[0].metric(
        "Total Records",
        f"{len(dataframe):,}",
    )

    metric_columns[1].metric(
        "Total Columns",
        f"{len(dataframe.columns):,}",
    )

    metric_columns[2].metric(
        "Duplicate Rows",
        f"{profile.get('duplicate_rows', 0):,}",
    )

    metric_columns[3].metric(
        "Missing Values",
        f"{total_missing:,}",
    )

    st.markdown("### Source Information")

    source_col1, source_col2 = st.columns(2)

    with source_col1:
        render_panel(
            "Source File",
            metadata.get("source_name", "Unknown"),
            [
                f"Format: {metadata.get('source_format', 'Unknown')}",
                f"Source type: {metadata.get('source_kind', 'Unknown')}",
                f"Encoding: {metadata.get('encoding', 'Not applicable')}",
            ],
        )

    with source_col2:
        file_size = metadata.get("file_size_bytes", 0)

        render_panel(
            "Ingestion Details",
            f"{file_size:,} bytes",
            [
                f"Records: {metadata.get('record_count', len(dataframe)):,}",
                f"Columns: {metadata.get('column_count', len(dataframe.columns)):,}",
                f"Ingested UTC: {metadata.get('ingested_at_utc', 'Unknown')}",
            ],
        )

    st.markdown("### Dataset Explorer")

    preview_tab, schema_tab, profile_tab = st.tabs(
        [
            "Data Preview",
            "Schema Explorer",
            "Column Profiling",
        ]
    )

    with preview_tab:
        st.markdown("#### Source Records")

        st.caption(
            f"Displaying the first {min(100, len(dataframe)):,} "
            f"of {len(dataframe):,} records."
        )

        st.dataframe(
            dataframe.head(100),
            use_container_width=True,
            hide_index=True,
        )

    with schema_tab:
        st.markdown("#### Discovered Structure")

        schema_rows = []

        for column, details in profile.get("columns", {}).items():
            schema_rows.append(
                {
                    "Column": column,
                    "Data Type": details.get("data_type", "Unknown"),
                    "Missing": details.get("missing_values", 0),
                    "Missing (%)": details.get("missing_percentage", 0),
                    "Unique Values": details.get("unique_values", 0),
                    "Sample Values": ", ".join(
                        str(value)
                        for value in details.get("sample_values", [])
                    ),
                }
            )

        st.dataframe(
            pd.DataFrame(schema_rows),
            use_container_width=True,
            hide_index=True,
        )

    with profile_tab:
        render_profile_results(profile)


# =========================================================
# SIDEBAR NAVIGATION
# =========================================================

with st.sidebar:

    st.markdown(
        """
        <div style="padding: 12px 5px 25px 5px;">
            <div style="font-size: 25px; font-weight: 750;">
                REPORTING PIPELINE
            </div>
            <div style="font-size: 11px; letter-spacing: 2px;
                        color: #B9D5EA;">
                LEGACY MODERNISATION
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### WORKSPACE")

    st.radio(
        "Navigation",
        [
            "Pipeline Overview",
            "Start New Pipeline Run",
            "Pipeline Roadmap",
        ],
        key="current_page",
        label_visibility="collapsed",
    )

    st.divider()

    st.markdown("### PIPELINE STATUS")

    st.markdown(
        """
        <div style="font-size: 13px; line-height: 2;">
            <span style="color: #8FE0B0;">●</span>
            Ingestion engine<br>
            <span style="color: #8FE0B0;">●</span>
            Dataset profiling<br>
            <span style="color: #F4CB72;">●</span>
            Multi-format connectors<br>
            <span style="color: #F4CB72;">●</span>
            Schema mapping<br>
            <span style="color: #F4CB72;">●</span>
            Transformation<br>
            <span style="color: #F4CB72;">●</span>
            Validation<br>
            <span style="color: #F4CB72;">●</span>
            Database migration
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()

    st.caption("Reporting Pipeline")
    st.caption("Legacy Data Modernisation")
    st.caption("Development build")


# =========================================================
# PAGE 1: PIPELINE OVERVIEW
# =========================================================

if st.session_state["current_page"] == "Pipeline Overview":

    render_header(
        "Legacy Data Modernisation",
        "A modular platform for ingesting, understanding, transforming "
        "and migrating legacy datasets.",
    )

    render_section_label("WORKSPACE / OVERVIEW")

    st.title("Pipeline Control Centre")

    st.markdown(
        """
        Legacy systems often store business-critical information in
        inconsistent formats, outdated structures and fragmented
        data sources. Migrating this information into modern
        infrastructure requires more than simply importing files.

        The Reporting Pipeline is designed as a reusable data
        modernisation framework. It will accept unfamiliar source
        datasets, inspect their structures, identify potential
        schema relationships, standardise records, validate
        transformations and prepare the resulting data for migration
        into a modern relational database.

        The platform is being developed around a generic processing
        engine rather than industry-specific assumptions. This allows
        the same underlying pipeline to work across different sectors
        while supporting configurable rules and human review wherever
        automated decisions are uncertain.
        """
    )

    st.button(
        "Start New Pipeline Run →",
        type="primary",
        use_container_width=True,
        on_click=go_to_new_pipeline,
    )

    st.divider()

    st.markdown("### Processing Architecture")

    st.markdown(
        """
        The intended workflow takes a source dataset through a series
        of independent but connected processing stages. Each stage
        should preserve source provenance and produce information
        that can be reviewed before the next stage begins.
        """
    )

    stages = [
        ("01", "Ingestion", "Available", True),
        ("02", "Profiling", "Available", True),
        ("03", "Schema Mapping", "Planned", False),
        ("04", "Transformation", "Planned", False),
        ("05", "Validation", "Planned", False),
        ("06", "Migration", "Planned", False),
    ]

    stage_columns = st.columns(3)

    for index, (number, name, status, available) in enumerate(stages):

        with stage_columns[index % 3]:

            stage_class = (
                "stage-active" if available else "stage-pending"
            )

            status_color = (
                "#16834A" if available else "#9A741F"
            )

            st.markdown(
                f"""
                <div class="stage {stage_class}">
                    <div style="font-size: 11px; color: #7B8995;">
                        STAGE {number}
                    </div>
                    <div class="stage-name">{name}</div>
                    <div class="stage-status"
                         style="color: {status_color};">
                        ● {status}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.divider()

    st.markdown("### Current Capabilities")

    col1, col2 = st.columns(2)

    with col1:
        render_panel(
            "Data Ingestion",
            "The current ingestion engine accepts CSV files through "
            "the Streamlit interface.",
            [
                "Supports file uploads and filesystem sources.",
                "Attempts common text encodings.",
                "Captures source name, format, encoding, file size "
                "and ingestion timestamp.",
                "Returns the loaded dataset together with its metadata.",
            ],
        )

    with col2:
        render_panel(
            "Dataset Profiling",
            "The profiling component inspects the ingested dataset "
            "without relying on industry-specific column names.",
            [
                "Record and column counts.",
                "Column data types and sample values.",
                "Missing-value counts and percentages.",
                "Unique values and duplicate-row counts.",
                "Numeric minimum, maximum, mean and median.",
            ],
        )

    st.divider()

    st.markdown("### Supported Test Environments")

    st.markdown(
        """
        The platform will be evaluated against five datasets from
        different industries. These provide different source
        structures and practical challenges for testing a reusable
        modernisation pipeline.
        """
    )

    environments = [
        (
            "Technology",
            "NASA HTTP Server Logs",
            "Historical server access logs. Tests log-oriented data "
            "rather than conventional business tables.",
        ),
        (
            "Finance",
            "UK Treasury COINS",
            "Public finance and expenditure data. Tests financial "
            "records, numeric fields and structured reporting data.",
        ),
        (
            "Healthcare",
            "Diabetes 130-US Hospitals",
            "1999–2008 hospital encounters. Tests clinical codes, "
            "categorical values and historical healthcare records.",
        ),
        (
            "Municipal",
            "NYC Sanitation Inspections",
            "Municipal inspection records. Tests operational data, "
            "dates, locations and administrative reporting structures.",
        ),
        (
            "Retail",
            "Online Retail II",
            "Historical online retail transactions. Tests transaction "
            "records, product information, quantities and monetary values.",
        ),
    ]

    env_columns = st.columns(5)

    for column, (industry, dataset, description) in zip(
        env_columns,
        environments,
    ):

        with column:
            st.markdown(
                f"""
                <div class="panel" style="min-height: 190px;">
                    <div style="font-size: 12px; color: #0A66C2;
                                font-weight: 700;">
                        {industry.upper()}
                    </div>
                    <div style="font-size: 14px; color: #123B5D;
                                font-weight: 650; margin-top: 8px;">
                        {dataset}
                    </div>
                    <p class="muted" style="margin-top: 10px;">
                        {description}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.divider()

    st.markdown("### Core Design Principles")

    principles = [
        (
            "Format-agnostic architecture",
            "The processing engine should not depend on one file format "
            "or one industry's schema.",
        ),
        (
            "Modular connectors",
            "Format-specific readers should be separate from the "
            "generic ingestion and processing engine.",
        ),
        (
            "Human-in-the-loop decisions",
            "Uncertain schema mappings and transformations should "
            "be presented for review rather than silently assumed.",
        ),
        (
            "No silent data loss",
            "Rejected or unprocessable records should be retained "
            "with explanations in a quarantine process.",
        ),
        (
            "Source preservation",
            "Original source data and provenance should remain available "
            "throughout the modernisation process.",
        ),
        (
            "Reconciliation and traceability",
            "The pipeline should account for source, processed, accepted "
            "and rejected records.",
        ),
        (
            "Reusable components",
            "The same engine should support all five test environments "
            "through configurable extensions.",
        ),
    ]

    for title, description in principles:
        st.markdown(f"**{title}**")
        st.markdown(
            f'<p class="muted">{description}</p>',
            unsafe_allow_html=True,
        )

    if st.session_state["pipeline_result"] is not None:

        st.divider()
        st.markdown("### Latest Ingestion")

        latest = st.session_state["pipeline_result"]
        metadata = latest["metadata"]

        st.info(
            f"Last processed dataset: **{metadata.get('source_name', 'Unknown')}**"
        )

        st.caption(
            f"Records: {metadata.get('record_count', 0):,} | "
            f"Columns: {metadata.get('column_count', 0):,} | "
            f"Format: {metadata.get('source_format', 'Unknown')}"
        )


# =========================================================
# PAGE 2: START NEW PIPELINE RUN
# =========================================================

elif st.session_state["current_page"] == "Start New Pipeline Run":

    render_header(
        "Start New Pipeline Run",
        "Upload a source dataset to initiate ingestion, metadata "
        "extraction and data profiling.",
        eyebrow="WORKSPACE / DATA INGESTION",
    )

    st.title("Dataset Ingestion")

    st.markdown(
        """
        Select a source file to begin a new pipeline run. The current
        implementation supports CSV ingestion. The connector
        architecture will be extended to accommodate additional
        legacy formats, including logs, text files, spreadsheets
        and structured data exports.
        """
    )

    st.info(
        "Currently supported: CSV, TSV, TXT, XLSX, XLS, XLSM, JSON, JSONL, XML, "
        "LOG, GZ, DAT, PARQUET, DBF"
    )

    upload_col, settings_col = st.columns([1.7, 1])

    with upload_col:

        st.markdown("#### Source Dataset")

        uploaded_file = st.file_uploader(
            "Upload legacy dataset",
            type=["csv", "tsv", "txt", "xlsx", "xls", "xlsm", "json", "jsonl", "xml", "log", "gz", "dat","parquet", "dbf"],
            help="Upload a legacy dataset for automatic ingestion and profiling.",
        )

        if uploaded_file is not None:

            st.success(f"Selected: {uploaded_file.name}")

            st.caption(
                f"File size: {uploaded_file.size:,} bytes"
            )

    with settings_col:

        st.markdown("#### Ingestion Settings")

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

    st.markdown("#### Processing")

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

        st.session_state["pipeline_result"] = None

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

            st.success(
                "Ingestion and profiling completed successfully."
            )

        except Exception as error:

            st.error(
                f"Dataset ingestion failed: {error}"
            )

    # -----------------------------------------------------
    # INGESTION RESULTS
    # -----------------------------------------------------

    result = st.session_state.get("pipeline_result")

    if result:

        st.divider()

        render_section_label("PROCESSING RESULTS")

        st.title("Dataset Analysis")

        render_pipeline_result(result)


# =========================================================
# PAGE 3: PIPELINE ROADMAP
# =========================================================

elif st.session_state["current_page"] == "Pipeline Roadmap":

    render_header(
        "Pipeline Development Roadmap",
        "Implementation milestones for the legacy data modernisation framework.",
        eyebrow="WORKSPACE / DEVELOPMENT",
    )

    st.title("Pipeline Development Roadmap")

    st.markdown(
        """
        Development is being carried out incrementally. The objective
        is to establish a reliable, extensible foundation before
        implementing schema mapping, transformation and migration.
        """
    )

    roadmap = [
        (
            "01",
            "Ingestion and Profiling",
            "Build a reusable ingestion engine, source metadata capture "
            "and generic profiling.",
            "Implemented",
        ),
        (
            "02",
            "Multi-format Connector Architecture",
            "Introduce format detection and modular connectors for "
            "delimited text, spreadsheets, structured data and logs. "
            "Preserve original source content and report parsing issues.",
            "Next",
        ),
        (
            "03",
            "Schema Mapping",
            "Identify source fields, infer potential target relationships, "
            "support configurable schemas and request human review "
            "for uncertain mappings.",
            "Planned",
        ),
        (
            "04",
            "Transformation",
            "Implement reusable transformation rules for data types, "
            "formats, normalisation and standardisation.",
            "Planned",
        ),
        (
            "05",
            "Validation and Reconciliation",
            "Validate transformed records, compare source and output "
            "counts, identify errors and preserve rejected records "
            "in quarantine with reasons.",
            "Planned",
        ),
        (
            "06",
            "PostgreSQL Migration",
            "Create target tables and migrate validated datasets "
            "into PostgreSQL with appropriate data types and constraints.",
            "Planned",
        ),
        (
            "07",
            "Lineage, Audit and Reporting",
            "Track source provenance, processing history, mapping "
            "decisions, validation outcomes and migration results.",
            "Planned",
        ),
    ]

    for number, name, description, status in roadmap:

        available = status == "Implemented"
        next_stage = status == "Next"

        status_color = (
            "#16834A" if available
            else "#0A66C2" if next_stage
            else "#9A741F"
        )

        st.markdown(
            f"""
            <div class="panel">
                <div style="display: flex; justify-content: space-between;
                            align-items: center; gap: 15px;">
                    <div>
                        <div style="font-size: 11px; color: #0A66C2;
                                    font-weight: 700;">
                            COMPONENT {number}
                        </div>
                        <div class="panel-title">{name}</div>
                        <div class="muted">{description}</div>
                    </div>
                    <div style="color: {status_color}; font-size: 12px;
                                font-weight: 700; white-space: nowrap;">
                        ● {status}
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()

    st.subheader("Implementation Priorities")

    priorities = [
        "Expand ingestion beyond CSV before developing schema mapping.",
        "Keep format-specific parsing separate from the generic engine.",
        "Preserve source files and raw records.",
        "Make parsing failures visible and reviewable.",
        "Avoid silent record exclusion during any processing stage.",
        "Build reusable components rather than industry-specific pipelines.",
        "Test each implementation against the five agreed datasets.",
    ]

    for priority in priorities:
        st.markdown(f"- {priority}")

    st.divider()

    st.subheader("Long-term Integration")

    st.markdown(
        """
        This project is intended to become the data ingestion and
        modernisation foundation for the wider portfolio.

        Once the pipeline is established, its standardised outputs
        can provide structured data to the Retail Intelligence
        Dashboard and contribute reusable ingestion, validation
        and data-processing capabilities to the Integrated Business
        Intelligence Platform.

        Integration will be introduced after the individual projects
        have stable, independently testable functionality.
        """
    )


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.caption(
    "Reporting Pipeline | Legacy Data Modernisation | Development Version"
)