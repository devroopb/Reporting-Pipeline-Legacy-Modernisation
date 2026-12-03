
import streamlit as st

from src.ui.components import (
    render_header,
    render_section_label,
    render_panel,
    render_next_stage_button,
)


ARCHITECTURE_STAGES = [
    {
        "tab": "01 Ingestion",
        "name": "Data Ingestion",
        "description": (
            "Accept legacy datasets through modular, format-specific "
            "connectors. The generic ingestion engine coordinates loading "
            "without embedding format-specific parsing logic."
        ),
        "capabilities": [
            "Format detection and connector selection.",
            "CSV, TSV, TXT, Excel, JSON, JSONL, XML, LOG, GZ, DAT, Parquet and DBF support.",
            "Source metadata and ingestion timestamp capture.",
            "Preservation of the original source dataset.",
        ],
        "status": "Implemented",
        "roadmap": (
            "The ingestion engine and multi-format connector architecture "
            "are implemented."
        ),
    },
    {
        "tab": "02 Profiling",
        "name": "Data Profiling",
        "description": (
            "Inspect source structures, distributions and data quality "
            "without relying on industry-specific assumptions."
        ),
        "capabilities": [
            "Record and column counts.",
            "Column data types and sample values.",
            "Missing-value counts and percentages.",
            "Unique values and duplicate-row detection.",
            "Numeric statistics and distributions.",
        ],
        "status": "Implemented",
        "roadmap": (
            "Generic dataset profiling and column-level inspection are implemented."
        ),
    },
    {
        "tab": "03 Schema Mapping",
        "name": "Schema Mapping",
        "description": (
            "Define how legacy fields relate to a target structure. "
            "AI can suggest mappings, while users retain control over "
            "the final decisions."
        ),
        "capabilities": [
            "AI-assisted field-name suggestions.",
            "Editable old-column to new-field mappings.",
            "Configurable data types and nullable decisions.",
            "Manual mapping and validation.",
            "Reusable JSON mapping specifications.",
        ],
        "status": "In progress",
        "roadmap": (
            "Complete the mapping workflow and connect approved specifications "
            "to the transformation engine."
        ),
    },
    {
        "tab": "04 Transformation",
        "name": "Data Transformation",
        "description": (
            "Apply mapping specifications to convert legacy records into "
            "a standardised target structure."
        ),
        "capabilities": [
            "Apply approved field mappings.",
            "Rename source columns.",
            "Convert data types.",
            "Enforce nullable and required-field decisions.",
            "Preserve transformation errors for review.",
        ],
        "status": "Planned",
        "roadmap": (
            "Build a reusable transformation engine accepting both generated "
            "and uploaded mapping specifications."
        ),
    },
    {
        "tab": "05 Validation",
        "name": "Data Validation",
        "description": (
            "Check transformed records against defined rules before "
            "they are considered ready for migration."
        ),
        "capabilities": [
            "Data type and schema checks.",
            "Required-field validation.",
            "Record-level error identification.",
            "Quarantine rejected records with explanations.",
            "Source-to-output reconciliation.",
        ],
        "status": "Planned",
        "roadmap": (
            "Implement validation rules, quarantine and reconciliation reporting."
        ),
    },
    {
        "tab": "06 Migration",
        "name": "Database Migration",
        "description": (
            "Prepare validated datasets for transfer into modern "
            "relational database infrastructure."
        ),
        "capabilities": [
            "Target table and schema preparation.",
            "Data type and constraint compatibility.",
            "Structured database loading.",
            "Migration outcome reporting.",
            "Migration audit trail.",
        ],
        "status": "Planned",
        "roadmap": (
            "Introduce PostgreSQL integration and database migration execution."
        ),
    },
]


def render_processing_architecture():
    stages = [
        {
            "name": "Ingestion",
            "description": (
                "The ingestion layer accepts legacy datasets from multiple "
                "file formats through a modular connector architecture. "
                "It detects formats, extracts records and metadata, and "
                "preserves the original source information."
            ),
            "capabilities": [
                "Automatic file format detection",
                "Modular file connectors",
                "CSV, TSV, TXT, Excel, JSON, JSONL, XML, LOG, GZ, DAT, Parquet and DBF support",
                "Source metadata and ingestion timestamps",
                "Preservation of original source data",
            ],
        },
        {
            "name": "Data Profiling",
            "description": (
                "The profiling layer examines ingested datasets to provide "
                "a structured view of their contents, quality and underlying "
                "data characteristics."
            ),
            "capabilities": [
                "Record and column counts",
                "Data type identification",
                "Missing-value counts and percentages",
                "Unique-value and duplicate-row analysis",
                "Sample values and numeric statistics",
            ],
        },
        {
            "name": "Schema Mapping",
            "description": (
                "The schema mapping layer connects legacy column names and "
                "structures to a proposed target schema. AI-assisted suggestions "
                "support the process, while users retain control over mapping "
                "decisions and approval."
            ),
            "capabilities": [
                "AI-assisted field name suggestions",
                "Editable old-column-to-new-field mappings",
                "Target data type and nullable/required configuration",
                "Manual mapping and validation",
                "Reusable JSON mapping specifications",
            ],
        },
        {
            "name": "Transformation",
            "description": (
                "The transformation layer is designed to apply approved "
                "mapping specifications to legacy datasets and prepare "
                "records for the target structure."
            ),
            "capabilities": [
                "Column renaming and field mapping",
                "Data type conversion",
                "Nullable and required-field enforcement",
                "Transformation error handling",
                "Preservation of source-to-target relationships",
            ],
        },
        {
            "name": "Validation",
            "description": (
                "The validation layer is designed to verify transformed "
                "datasets against target schema requirements and identify "
                "data quality issues before migration."
            ),
            "capabilities": [
                "Target schema validation",
                "Data type and required-field checks",
                "Record-level validation",
                "Identification and quarantine of invalid records",
                "Source-to-target reconciliation",
            ],
        },
        {
            "name": "Database Migration",
            "description": (
                "The migration layer is designed to prepare validated "
                "datasets for structured loading into a target database, "
                "with migration outcomes recorded for traceability."
            ),
            "capabilities": [
                "Target schema and table preparation",
                "Database connectivity",
                "Structured data loading",
                "Migration outcome reporting",
                "Audit and reconciliation records",
            ],
        },
    ]

    tabs = st.tabs([stage["name"] for stage in stages])

    for tab, stage in zip(tabs, stages):
        with tab:
            st.markdown(f"### {stage['name']}")
            st.write(stage["description"])

            st.markdown("**Key capabilities**")
            for capability in stage["capabilities"]:
                st.markdown(f"- {capability}")


def render():
    render_header(
        "Legacy Data Modernisation",
        "A modular platform for ingesting, understanding, transforming "
        "and migrating legacy datasets.",
    )

    render_section_label("PROJECT PURPOSE")
    st.title("Modernising Legacy Data")

    st.markdown(
        """
        Legacy systems often store business-critical information in
        inconsistent formats, outdated structures and fragmented
        data sources. Migrating this information into modern
        infrastructure requires more than simply importing files.

        The Reporting Pipeline is designed as a reusable data
        modernisation framework. It accepts unfamiliar source datasets,
        inspects their structures, identifies potential schema
        relationships, standardises records, validates transformations
        and prepares the resulting data for migration into modern
        relational databases.

        The platform is built around a generic processing engine rather
        than industry-specific assumptions. The same underlying pipeline
        can work across different sectors while supporting configurable
        rules and human review wherever automated decisions are uncertain.
        """
    )

    st.divider()
    render_section_label("PROCESSING ARCHITECTURE")
    st.title("From Legacy Data to Modern Infrastructure")
    render_processing_architecture()

    st.divider()
    render_section_label("CORE DESIGN PRINCIPLES")

    principles = [
        (
            "Industry-agnostic processing",
            "The processing engine should not depend on one industry's "
            "schema, terminology or column names.",
        ),
        (
            "Modular connectors",
            "Format-specific readers remain separate from the generic "
            "ingestion and processing engine.",
        ),
        (
            "Human-in-the-loop decisions",
            "Uncertain mappings and transformations are presented for "
            "review rather than silently assumed.",
        ),
        (
            "No silent data loss",
            "Rejected or unprocessable records are retained with "
            "explanations through a quarantine process.",
        ),
        (
            "Source preservation",
            "Original source data and provenance remain available "
            "throughout the modernisation process.",
        ),
        (
            "Reconciliation and traceability",
            "The pipeline accounts for source, processed, accepted "
            "and rejected records.",
        ),
        (
            "Reusable components",
            "The same engine supports varied datasets through "
            "configurable extensions without industry-specific assumptions.",
        ),
    ]

    principle_columns = st.columns(2)

    for index, (title, description) in enumerate(principles):
        with principle_columns[index % 2]:
            render_panel(title, description)

    st.divider()
    render_next_stage_button("Start New Pipeline Run →", "Ingestion")