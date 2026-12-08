
from __future__ import annotations

import pandas as pd
import streamlit as st

from src.ui.components import render_header, render_next_stage_button
from src.ui.state import set_stage_milestone

from src.pipeline.migration.database_connector import create_connector
from src.pipeline.migration.migration_engine import MigrationEngine
from src.pipeline.migration.reconciliation_engine import (
    ReconciliationEngine,
)


DATABASE_TYPES = [
    "PostgreSQL",
    "MySQL",
    "Microsoft SQL Server",
    "Oracle Database",
    "SQLite",
]


def _render_destination_configuration(database_type: str) -> dict:
    """Render the connection fields for the selected database."""

    config = {}

    if database_type == "SQLite":
        config["database_path"] = st.text_input(
            "Database file path",
            value="data/migration.db",
            help="Path is relative to the project root unless absolute.",
        )

    else:
        col1, col2 = st.columns(2)

        with col1:
            config["host"] = st.text_input(
                "Host / Server",
                placeholder="localhost or database server address",
            )

        with col2:
            default_ports = {
                "PostgreSQL": 5432,
                "MySQL": 3306,
                "Microsoft SQL Server": 1433,
                "Oracle Database": 1521,
            }

            config["port"] = st.number_input(
                "Port",
                min_value=1,
                max_value=65535,
                value=default_ports[database_type],
                step=1,
            )

        col1, col2 = st.columns(2)

        with col1:
            if database_type == "Oracle Database":
                config["service_name"] = st.text_input(
                    "Service Name",
                    placeholder="Oracle service name",
                )
            else:
                config["database"] = st.text_input(
                    "Database",
                    placeholder="Database name",
                )

        with col2:
            config["username"] = st.text_input(
                "Username",
                placeholder="Database username",
            )

        config["password"] = st.text_input(
            "Password",
            type="password",
        )

        if database_type == "Microsoft SQL Server":
            config["driver"] = st.text_input(
                "ODBC Driver",
                value="ODBC Driver 18 for SQL Server",
            )

    return config


def _validate_configuration(
    database_type: str,
    config: dict,
) -> str | None:
    """Return a configuration error, or None when valid."""

    if database_type == "SQLite":
        if not str(config.get("database_path", "")).strip():
            return "Enter a SQLite database file path."

        return None

    required_fields = [
        "host",
        "username",
        "password",
    ]

    if database_type == "Oracle Database":
        required_fields.append("service_name")
    else:
        required_fields.append("database")

    for field in required_fields:
        if not str(config.get(field, "")).strip():
            return f"Enter the {field.replace('_', ' ')}."

    if database_type == "Microsoft SQL Server":
        if not str(config.get("driver", "")).strip():
            return "Enter the SQL Server ODBC driver."

    return None


def _test_connection(connector) -> None:
    """Test the destination connection and always close it."""

    connection = connector.connect()

    if connection is None:
        raise ConnectionError(
            "The database connector did not return a connection."
        )

    connection.close()


def _render_connection_summary(
    database_type: str,
    config: dict,
    table_name: str,
):
    st.markdown("### Destination Summary")

    if database_type == "SQLite":
        st.write(f"**Database:** SQLite")
        st.write(f"**File:** `{config['database_path']}`")
    else:
        st.write(f"**Database:** {database_type}")
        st.write(f"**Host:** `{config['host']}`")
        st.write(f"**Port:** `{config['port']}`")

        if database_type == "Oracle Database":
            st.write(
                f"**Service:** `{config['service_name']}`"
            )
        else:
            st.write(f"**Database:** `{config['database']}`")

    st.write(f"**Destination table:** `{table_name}`")


def render():
    render_header(
        "Database Migration",
        "Transfer validated records into a selected database and "
        "verify the migration outcome.",
        eyebrow="WORKSPACE / 06 DATABASE MIGRATION",
    )

    validation_result = st.session_state.get(
        "validation_result"
    )

    transformation_specification = st.session_state.get(
        "active_transformation_specification"
    )

    saved_files = st.session_state.get(
        "validation_saved_files"
    )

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

    dataframe = validation_result.get("valid_data")

    if not isinstance(dataframe, pd.DataFrame):
        st.error(
            "Validated dataset is unavailable or invalid."
        )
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
        "Only accepted records are transferred. Quarantined records "
        "remain excluded from migration."
    )

    with st.expander("Preview accepted records"):
        st.dataframe(
            dataframe.head(20),
            use_container_width=True,
        )

    st.divider()

    st.markdown("### Destination Configuration")

    database_type = st.selectbox(
        "Destination Database",
        options=DATABASE_TYPES,
        index=0,
        key="migration_database_type_selection",
    )

    config = _render_destination_configuration(
        database_type
    )

    table_name = st.text_input(
        "Destination Table",
        value="migrated_records",
        key="migration_table_name_input",
    )

    configuration_error = _validate_configuration(
        database_type,
        config,
    )

    if configuration_error:
        st.warning(configuration_error)

    st.divider()

    st.markdown("### Migration")

    if st.button(
        "Start Database Migration",
        type="primary",
        use_container_width=True,
        disabled=dataframe.empty or configuration_error is not None,
        key="start_database_migration",
    ):
        if not table_name.strip():
            st.error("Enter a destination table name.")
            return

        try:
            connector = create_connector(
                database_type,
                **config,
            )

            with st.spinner(
                f"Connecting to {database_type}..."
            ):
                _test_connection(connector)

            set_stage_milestone(
                "Database Migration",
                "connection_established",
            )

            _render_connection_summary(
                database_type,
                config,
                table_name.strip(),
            )

            engine = MigrationEngine()

            with st.spinner(
                f"Migrating records to {database_type}..."
            ):
                result = engine.migrate(
                    dataframe=dataframe,
                    connector=connector,
                    table_name=table_name.strip(),
                    target_schema=(
                        transformation_specification.get(
                            "target_schema"
                        )
                        if isinstance(
                            transformation_specification,
                            dict,
                        )
                        else None
                    ),
                )

            st.session_state["migration_result"] = (
                result.to_dict()
            )

            st.session_state["migration_database_type"] = (
                database_type
            )

            st.session_state["migration_connector_config"] = (
                config.copy()
            )

            st.session_state["migration_table_name"] = (
                table_name.strip()
            )

            if result.status in (
                "completed",
                "completed_with_errors",
            ):
                set_stage_milestone(
                    "Database Migration",
                    "migration_completed",
                )

            st.rerun()

        except Exception as error:
            st.error(
                f"Migration could not be completed: {error}"
            )

    migration_result = st.session_state.get(
        "migration_result"
    )

    if not isinstance(migration_result, dict):
        return

    st.divider()

    st.markdown("### Migration Results")

    status = migration_result.get(
        "status",
        "unknown",
    )

    if status == "completed":
        st.success(
            "Migration completed successfully."
        )

    elif status == "completed_with_errors":
        st.warning(
            "Migration completed with record-level errors."
        )

    else:
        st.error(
            migration_result.get("error_message")
            or "Migration failed."
        )
        return

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Migrated",
        f"{migration_result.get('migrated_records', 0):,}",
    )

    col2.metric(
        "Failed",
        f"{migration_result.get('failed_records', 0):,}",
    )

    col3.metric(
        "Attempted",
        f"{migration_result.get('attempted_records', 0):,}",
    )

    errors = migration_result.get("errors", [])

    if errors:
        st.markdown("#### Failed Records")

        st.dataframe(
            pd.DataFrame(errors),
            use_container_width=True,
        )

    database_type = st.session_state.get(
        "migration_database_type"
    )

    connector_config = st.session_state.get(
        "migration_connector_config"
    )

    table_name = st.session_state.get(
        "migration_table_name"
    )

    if not database_type or not isinstance(
        connector_config,
        dict,
    ):
        st.error(
            "The saved migration connection configuration is unavailable. "
            "Run the migration again."
        )
        return

    _render_connection_summary(
        database_type,
        connector_config,
        table_name,
    )

    st.divider()

    st.markdown("### Post-Migration Reconciliation")

    reconciliation = migration_result.get(
        "reconciliation",
        {},
    )

    if not reconciliation:
        if st.button(
            "Run Reconciliation",
            type="primary",
            use_container_width=True,
            key="run_migration_reconciliation",
        ):
            try:
                connector = create_connector(
                    database_type,
                    **connector_config,
                )

                reconciliation_engine = (
                    ReconciliationEngine()
                )

                with st.spinner(
                    "Comparing source and destination records..."
                ):
                    reconciliation = (
                        reconciliation_engine.reconcile(
                            dataframe=dataframe,
                            connector=connector,
                            table_name=table_name,
                        )
                    )

                st.session_state[
                    "migration_result"
                ]["reconciliation"] = reconciliation

                if reconciliation.get("passed"):
                    set_stage_milestone(
                        "Database Migration",
                        "reconciliation_completed",
                    )

                st.rerun()

            except Exception as error:
                st.error(
                    f"Reconciliation could not be completed: {error}"
                )

    if reconciliation:
        if reconciliation.get("passed"):
            st.success(
                "Post-migration reconciliation passed."
            )
        else:
            st.error(
                reconciliation.get("error")
                or "Post-migration reconciliation failed."
            )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Source Records",
            f"{reconciliation.get('source_record_count', 0):,}",
        )

        col2.metric(
            "Matched Records",
            f"{reconciliation.get('matched_record_count', 0):,}",
        )

        col3.metric(
            "Missing Records",
            f"{reconciliation.get('missing_record_count', 0):,}",
        )

        missing_records = reconciliation.get(
            "missing_records",
            [],
        )

        if missing_records:
            st.markdown("#### Missing Records")

            st.dataframe(
                pd.DataFrame(missing_records),
                use_container_width=True,
            )

    st.divider()

    if (
        status in ("completed", "completed_with_errors")
        and reconciliation.get("passed")
    ):
        st.success(
            "Database migration and post-migration reconciliation "
            "are complete."
        )

        st.markdown("### Next Stage")

        render_next_stage_button(
            "Continue to Reporting →",
            "Reporting",
        )