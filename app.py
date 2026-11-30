
import json
from pathlib import Path

import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parent
PROFILE_PATH = ROOT / "data" / "staging" / "diabetes_profile.json"

st.set_page_config(
    page_title="Reporting Pipeline | Legacy Modernisation",
    page_icon="🔄",
    layout="wide"
)

st.title("Reporting Pipeline & Legacy Data Modernisation")
st.caption("Generic data ingestion, transformation, validation and migration platform")

st.divider()

st.subheader("Pipeline Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Processing Engine", "In Development")
col2.metric("Source Connectors", "1")
col3.metric("Data Validation", "Pending")
col4.metric("Database Migration", "Pending")

st.divider()

st.subheader("Dataset Explorer")

if PROFILE_PATH.exists():
    with open(PROFILE_PATH, "r", encoding="utf-8") as file:
        profile = json.load(file)

    col1, col2, col3 = st.columns(3)

    col1.metric("Records", f"{profile['record_count']:,}")
    col2.metric("Columns", profile["column_count"])
    col3.metric("Duplicate Rows", f"{profile['duplicate_rows']:,}")

    st.subheader("Schema Overview")

    rows = []

    for column, details in profile["columns"].items():
        rows.append({
            "Column": column,
            "Data Type": details["data_type"],
            "Missing Values": details["missing_values"],
            "Missing (%)": details["missing_percentage"],
            "Unique Values": details["unique_values"],
            "Sample Values": ", ".join(details["sample_values"])
        })

    st.dataframe(
        pd.DataFrame(rows),
        use_container_width=True,
        hide_index=True
    )

else:
    st.info(
        "No profiling report found. Run the ingestion and profiling "
        "process to populate the Dataset Explorer."
    )

st.divider()

st.subheader("Development Modules")

modules = [
    ("Data Ingestion", "In development"),
    ("Schema Discovery", "In development"),
    ("Data Profiling", "In development"),
    ("Schema Mapping", "Planned"),
    ("Transformation Engine", "Planned"),
    ("Data Validation", "Planned"),
    ("Database Migration", "Planned"),
    ("Data Lineage", "Planned"),
    ("Reporting", "Planned")
]

for name, status in modules:
    st.write(f"**{name}** — {status}")

st.caption("Reporting Pipeline Legacy Modernisation | Development Version")
