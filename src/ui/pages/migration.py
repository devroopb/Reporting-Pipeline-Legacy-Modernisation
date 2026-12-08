
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from src.ui.components import render_header
from src.ui.state import set_stage_milestone

from src.pipeline.migration.database_connector import create_connector
from src.pipeline.migration.migration_engine import MigrationEngine
from src.pipeline.migration.reconciliation_engine import (
    ReconciliationEngine,
)


DEFAULT_EXPORT_FILENAME = "modernised_legacy_data.db"
DEFAULT_TABLE_NAME = "migrated_records"


def _percentage(numerator: int, denominator: int) -> str:
    """Calculate a percentage safely."""

    if denominator <= 0:
        return "N/A"

    return f"{(numerator / denominator) * 100:.1f}%"


def _validate_export_filename(filename: str) -> str:
    """Validate and normalise a SQLite export filename."""

    filename = filename.strip()

    if not filename:
        raise ValueError("Enter a database filename.")

    if Path(filename).name != filename:
        raise ValueError(
            "Enter a filename only, without directory paths."
        )

    if not filename.lower().endswith(".db"):
        filename += ".db"

    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.db", filename):
        raise ValueError(
            "Use only letters, numbers, underscores, hyphens and periods."
        )

    return filename


def _validate_table_name(table_name: str) -> str:
    """Validate a SQLite table name."""

    table_name = table_name.strip()

    if not table_name:
        raise ValueError("Enter a destination table name.")

    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table_name):
        raise ValueError(
            "Table names must start with a letter or underscore and "
            "contain only letters, numbers and underscores."
        )

    return table_name


def _render_import_guidance() -> None:
    """Explain how to transfer the SQLite export into other databases."""

    st.markdown("### Using the Export with Other Databases")

    st.info(
        "The downloaded file is a SQLite database. Other database "
        "platforms cannot normally open this file as their own database. "
        "You must transfer its table and records into the destination "
        "database using an import or migration tool."
    )

    with st.expander("PostgreSQL"):
        st.markdown(
            """
            **Recommended approach: pgloader**

            1. Install PostgreSQL and create a destination database.
            2. Install [pgloader](https://pgloader.io/).
            3. Configure pgloader to use the downloaded SQLite file as
               its source and PostgreSQL as its destination.
            4. Run the migration and review the resulting table and data.

            Alternatively, export the SQLite table to CSV and import it
            into PostgreSQL using `COPY` or `\\copy`.
            """
        )

    with st.expander("MySQL"):
        st.markdown(
            """
            **Recommended approach: MySQL Workbench**

            1. Create a destination database in MySQL.
            2. Open MySQL Workbench and connect to the server.
            3. Export the required SQLite table to CSV.
            4. Use the Table Data Import Wizard to import the CSV.
            5. Review the column types and imported records.
            """
        )

    with st.expander("Microsoft SQL Server"):
        st.markdown(
            """
            **Recommended approach: SQL Server Management Studio (SSMS)**

            1. Create a destination database in SQL Server.
            2. Export the SQLite table to CSV.
            3. In SSMS, use the Import Flat File or Import Data wizard.
            4. Select the CSV file and configure the destination table.
            5. Review the data types and imported records.
            """
        )

    with st.expander("Oracle Database"):
        st.markdown(
            """
            **Recommended approach: Oracle SQL Developer**

            1. Create a destination schema or table in Oracle.
            2. Export the SQLite table to CSV.
            3. Connect to Oracle using SQL Developer.
            4. Use the table import wizard to load the CSV data.
            5. Verify the resulting table and records.
            """
        )

    with st.expander("Important considerations when importing"):
        st.markdown(
            """
            SQLite and other database platforms do not use exactly the
            same data types or constraint systems.

            Before importing, review:

            - **Data types:** Map SQLite types to appropriate destination
              types, such as `INTEGER`, `VARCHAR`, `DATE` and `DECIMAL`.
            - **Primary keys:** Verify primary key and identity behaviour.
            - **Constraints:** Recreate required, unique and foreign key
              constraints where applicable.
            - **Indexes:** Recreate indexes required for query performance.
            - **Null values:** Confirm that nullable fields are handled
              consistently.
            - **Encoding:** Verify text encoding and special characters.

            Always test the import on a sample before using it in a
            production database.
            """
        )


def _render_migration_report(
    migration_result: dict,
    reconciliation: dict,
) -> None:
    """Display the consolidated migration and reconciliation report."""

    st.markdown("### Migration Report")

    status = migration_result.get("status", "unknown")

    if status == "completed":
        st.success("Migration engine reports successful completion.")

    elif status == "completed_with_errors":
        st.warning(
            "Migration completed with record-level errors. "
            "Review the exceptions below."
        )

    else:
        st.error(
            migration_result.get("error_message")
            or "Migration failed."
        )
        return

    migrated = migration_result.get("migrated_records", 0)
    failed = migration_result.get("failed_records", 0)
    attempted = migration_result.get("attempted_records", 0)

    st.markdown("#### Migration Summary")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Attempted", f"{attempted:,}")
    col2.metric("Migrated", f"{migrated:,}")
    col3.metric("Failed", f"{failed:,}")
    col4.metric(
        "Success Rate",
        _percentage(migrated, attempted),
    )

    errors = migration_result.get("errors", [])

    if errors:
        with st.expander(
            f"View migration exceptions ({len(errors):,})"
        ):
            st.dataframe(
                pd.DataFrame(errors),
                use_container_width=True,
            )

    st.divider()

    st.markdown("#### Post-Migration Reconciliation")

    if not reconciliation:
        st.warning(
            "Reconciliation results are unavailable. "
            "The migration outcome cannot yet be fully verified."
        )
        return

    if reconciliation.get("passed"):
        st.success("Post-migration reconciliation passed.")
    else:
        st.error(
            reconciliation.get("error")
            or "Post-migration reconciliation did not pass."
        )

    source_count = reconciliation.get("source_record_count", 0)
    matched_count = reconciliation.get("matched_record_count", 0)
    missing_count = reconciliation.get("missing_record_count", 0)

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Source Records", f"{source_count:,}")
    col2.metric("Matched", f"{matched_count:,}")
    col3.metric("Missing", f"{missing_count:,}")
    col4.metric(
        "Match Rate",
        _percentage(matched_count, source_count),
    )

    missing_records = reconciliation.get("missing_records", [])

    if missing_records:
        with st.expander(
            f"View missing destination records ({len(missing_records):,})"
        ):
            if reconciliation.get("missing_records_truncated"):
                st.caption(
                    "Showing a limited sample of missing record groups. "
                    "The total missing-record count above is exact."
                )
            st.dataframe(
                pd.DataFrame(missing_records),
                use_container_width=True,
            )


def _render_final_outcome(
    migration_result: dict,
    reconciliation: dict,
) -> None:
    """Summarise the overall migration outcome."""

    status = migration_result.get("status")
    reconciliation_passed = reconciliation.get("passed", False)

    st.divider()
    st.markdown("### Overall Outcome")

    if status == "completed" and reconciliation_passed:
        st.success(
            "Database migration and post-migration reconciliation "
            "completed successfully. All migration and reconciliation "
            "checks passed."
        )

    elif status == "completed_with_errors" and reconciliation_passed:
        st.warning(
            "Migration and reconciliation completed, but some records "
            "failed migration. Review the migration exceptions before "
            "treating the destination database as complete."
        )

    elif status in ("completed", "completed_with_errors"):
        st.error(
            "Migration execution finished, but reconciliation did not "
            "pass. The destination database requires investigation."
        )


def _generate_sqlite_export(
    dataframe: pd.DataFrame,
    table_name: str,
    export_filename: str,
    target_schema,
) -> None:
    """Create, migrate, reconcile and store a downloadable SQLite file."""

    file_descriptor, database_path = tempfile.mkstemp(
        prefix="modernised_legacy_",
        suffix=".db",
    )
    os.close(file_descriptor)

    try:
        connector = create_connector(
            "SQLite",
            database_path=database_path,
        )

        with st.spinner("Migrating validated records into SQLite..."):
            result = MigrationEngine().migrate(
                dataframe=dataframe,
                connector=connector,
                table_name=table_name,
                target_schema=target_schema,
            )

        result_dict = result.to_dict()

        st.session_state["migration_result"] = result_dict
        st.session_state["migration_database_type"] = "SQLite"
        st.session_state["migration_table_name"] = table_name
        st.session_state["migration_database_path"] = database_path
        st.session_state["migration_export_filename"] = export_filename

        if result.status not in (
            "completed",
            "completed_with_errors",
        ):
            st.session_state.pop("migration_export_bytes", None)
            st.session_state.pop("migration_reconciliation", None)
            return

        set_stage_milestone(
            "Database Migration",
            "connection_established",
        )

        set_stage_milestone(
            "Database Migration",
            "migration_completed",
        )

        # Exclude records that failed migration from reconciliation.
        failed_indices = {
            error.get("row_index")
            for error in result_dict.get("errors", [])
            if error.get("row_index") is not None
        }

        if failed_indices:
            reconciliation_data = dataframe.loc[
                ~dataframe.index.isin(failed_indices)
            ].copy()
        else:
            reconciliation_data = dataframe.copy()

        reconciliation_connector = create_connector(
            "SQLite",
            database_path=database_path,
        )

        with st.spinner("Reconciling migrated records..."):
            reconciliation = ReconciliationEngine().reconcile(
                dataframe=reconciliation_data,
                connector=reconciliation_connector,
                table_name=table_name,
            )

        result_dict["reconciliation"] = reconciliation

        st.session_state["migration_result"] = result_dict
        st.session_state["migration_reconciliation"] = reconciliation

        if reconciliation.get("passed"):
            set_stage_milestone(
                "Database Migration",
                "reconciliation_completed",
            )

        # Store the actual database produced by the migration engine.
        st.session_state["migration_export_bytes"] = Path(
            database_path
        ).read_bytes()

    except Exception:
        st.session_state.pop("migration_export_bytes", None)
        st.session_state.pop("migration_reconciliation", None)
        raise


def render():
    render_header(
        "Database Migration",
        "Generate a portable SQLite database from validated records "
        "and verify the migration outcome.",
        eyebrow="WORKSPACE / 06 DATABASE MIGRATION",
    )

    validation_result = st.session_state.get("validation_result")

    transformation_specification = st.session_state.get(
        "active_transformation_specification"
    )

    saved_files = st.session_state.get("validation_saved_files")

    if not isinstance(validation_result, dict):
        st.warning(
            "Complete validation before starting database migration."
        )
        return

    if not saved_files:
        st.warning(
            "Save the validation results before starting database migration."
        )
        return

    # Only validated, accepted records can enter the migration engine.
    dataframe = validation_result.get("valid_data")

    if not isinstance(dataframe, pd.DataFrame):
        st.error("Validated dataset is unavailable or invalid.")
        return

    summary = validation_result.get("summary", {})

    st.markdown("### Validated Dataset")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Accepted Records",
        f"{len(dataframe):,}",
    )

    col2.metric(
        "Quarantined Records",
        f"{summary.get('rejected_records', 0):,}",
    )

    col3.metric(
        "Columns",
        f"{len(dataframe.columns):,}",
    )

    st.caption(
        "Only accepted records are included in the SQLite database. "
        "Quarantined records remain excluded."
    )

    with st.expander("Preview accepted records"):
        st.dataframe(
            dataframe.head(20),
            use_container_width=True,
        )

    st.divider()

    st.markdown("### SQLite Database Export")

    st.write(
        "Configure the database filename and destination table before "
        "generating the SQLite export."
    )

    col1, col2 = st.columns(2)

    with col1:
        export_filename_input = st.text_input(
            "Database Filename",
            value=DEFAULT_EXPORT_FILENAME,
            key="migration_export_filename_input",
            help="The filename of the downloadable SQLite database.",
        )

    with col2:
        table_name_input = st.text_input(
            "Destination Table",
            value=DEFAULT_TABLE_NAME,
            key="migration_table_name_input",
            help="The table created inside the SQLite database.",
        )

    st.caption(
        "The filename identifies the database file. The table name "
        "identifies the table containing your migrated records."
    )

    filename_valid = True
    table_valid = True

    try:
        export_filename = _validate_export_filename(
            export_filename_input
        )
    except ValueError as error:
        filename_valid = False
        st.warning(str(error))

    try:
        table_name = _validate_table_name(table_name_input)
    except ValueError as error:
        table_valid = False
        st.warning(str(error))

    if dataframe.empty:
        st.warning(
            "The validated dataset contains no accepted records. "
            "There is nothing to migrate."
        )

    if st.button(
        "Generate SQLite Database",
        type="primary",
        use_container_width=True,
        disabled=(
            dataframe.empty
            or not filename_valid
            or not table_valid
        ),
        key="generate_sqlite_database",
    ):
        # Clear the previous run before starting a new migration.
        st.session_state.pop("migration_result", None)
        st.session_state.pop("migration_export_bytes", None)
        st.session_state.pop("migration_reconciliation", None)
        st.session_state.pop("migration_export_filename", None)

        try:
            target_schema = (
                transformation_specification.get("target_schema")
                if isinstance(transformation_specification, dict)
                else None
            )

            _generate_sqlite_export(
                dataframe=dataframe,
                table_name=table_name,
                export_filename=export_filename,
                target_schema=target_schema,
            )

            st.rerun()

        except Exception as error:
            st.error(
                f"SQLite database generation failed: {error}"
            )

    migration_result = st.session_state.get("migration_result")

    if not isinstance(migration_result, dict):
        _render_import_guidance()
        return

    st.divider()

    reconciliation = st.session_state.get(
        "migration_reconciliation",
        {},
    )

    _render_migration_report(
        migration_result=migration_result,
        reconciliation=reconciliation,
    )

    export_bytes = st.session_state.get("migration_export_bytes")

    if export_bytes:
        st.divider()

        st.markdown("### Download Database")

        st.success(
            f"`{st.session_state.get('migration_export_filename', DEFAULT_EXPORT_FILENAME)}` "
            "has been generated and is ready for download."
        )

        st.download_button(
            label="Download SQLite Database",
            data=export_bytes,
            file_name=st.session_state.get(
                "migration_export_filename",
                DEFAULT_EXPORT_FILENAME,
            ),
            mime="application/vnd.sqlite3",
            type="primary",
            use_container_width=True,
            key="download_sqlite_database",
        )

        st.caption(
            f"Database table: `{st.session_state.get('migration_table_name', DEFAULT_TABLE_NAME)}`. "
            "This is the actual SQLite database produced by the migration engine."
        )

    _render_import_guidance()

    if migration_result.get("status") in (
        "completed",
        "completed_with_errors",
    ):
        _render_final_outcome(
            migration_result=migration_result,
            reconciliation=reconciliation,
        )