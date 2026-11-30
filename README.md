
# Reporting Pipeline Legacy Modernisation

A modular, schema-agnostic data ingestion, transformation, validation and migration platform designed to modernise data from legacy systems.

## Project Objective

Build a reusable data engineering pipeline capable of ingesting heterogeneous datasets, discovering their schemas, profiling data quality, applying configurable transformations, validating records and migrating standardised data into modern storage systems.

The platform is designed to work across industries and data domains without relying on fixed business schemas.

## Core Capabilities

- Multi-format data ingestion (CSV, Excel, SQLite and relational databases)
- Automatic schema discovery and data profiling
- Configurable schema mapping
- Reusable data transformation engine
- Data validation and quality checks
- Duplicate detection and record reconciliation
- PostgreSQL migration
- Data lineage and audit logging
- Data-quality reporting and visualisation
- Extensible architecture for additional connectors and formats

## Architecture

The pipeline follows a modular processing architecture:

1. Source connectors
2. Data ingestion
3. Schema discovery and profiling
4. Schema mapping
5. Data transformation
6. Data validation
7. Staging and storage
8. Database migration
9. Data lineage and reporting

Dataset-specific rules are maintained separately from the core processing engine.

## Initial Test Dataset

**Diabetes 130-US Hospitals (1999–2008)**

- Source: UCI Machine Learning Repository
- Records: 101,766 hospital encounters
- Files: `diabetic_data.csv` and `IDS_mapping.csv`
- Purpose: Historical dataset for testing ingestion, profiling, schema discovery and data quality operations.

Original dataset: https://archive.ics.uci.edu/dataset/296/diabetes+130+us+hospitals+for+years+1999-2008

License: CC BY 4.0. Dataset attribution will be retained.

## Technology Stack

- Python
- Pandas
- SQLAlchemy
- SQLite
- PostgreSQL
- Streamlit
- Plotly
- PyYAML
- Pytest

## Project Structure

```text
Reporting Pipeline Legacy Modernisation/
│
├── data/
│   ├── raw/
│   ├── staging/
│   ├── processed/
│   ├── quarantine/
│   └── exports/
│
├── config/
│   └── datasets/
│
├── src/
│   └── pipeline/
│       ├── core/
│       ├── connectors/
│       ├── profiling/
│       ├── mapping/
│       ├── transformation/
│       ├── validation/
│       ├── storage/
│       ├── migration/
│       ├── lineage/
│       └── reporting/
│
├── tests/
├── logs/
├── docs/
├── app.py
├── run_profile.py
├── requirements.txt
├── README.md
└── .gitignore
```

## Setup

Create and activate the virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

## Run the Application

```powershell
python -m streamlit run app.py
```

## Development Roadmap

### Milestone 1 — Extraction and Profiling
- CSV, Excel and SQLite connectors
- Automatic schema discovery
- Data profiling
- Raw-data preservation
- Staging

### Milestone 2 — Transformation
- Configurable schema mapping
- Data standardisation
- Data cleaning
- Duplicate identification

### Milestone 3 — Validation and Migration
- Data quality validation
- Reconciliation
- PostgreSQL migration
- Incremental loading
- Error isolation and audit trails

### Milestone 4 — Reporting and Integration
- Pipeline monitoring
- Data-quality reporting
- Export functionality
- Reusable interfaces for integration with other applications

## Design Principles

- Schema-agnostic core architecture
- Modular and reusable components
- No silent record deletion
- Preservation of original source data
- Configurable dataset-specific rules
- Reproducible and auditable processing
- Separation of processing logic from the user interface