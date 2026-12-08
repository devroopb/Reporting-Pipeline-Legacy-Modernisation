# Reporting Pipeline Legacy Modernisation

A modular, schema-agnostic data engineering platform for ingesting, profiling, transforming, validating and migrating data from legacy systems into modern database environments.

The project demonstrates an end-to-end approach to legacy data modernisation, with an emphasis on reusable processing components, data quality, controlled transformations, migration integrity and post-migration reconciliation.

## Project Overview

Legacy systems often contain inconsistent schemas, incomplete records, duplicated data and varying data formats. Migrating this information requires more than simply transferring records between databases.

This project implements a modular pipeline that processes heterogeneous datasets through a sequence of controlled stages. It separates reusable processing logic from the user interface and keeps dataset-specific configuration separate from the underlying engines.

The architecture is designed to be industry-agnostic, allowing the pipeline to be adapted to different datasets and business domains without hardcoding a particular business schema.

## Core Capabilities

- **Multi-format ingestion:** Import data from CSV, Excel, SQLite and supported relational database sources.
- **Schema discovery and profiling:** Inspect source structures, identify data types, and assess completeness, uniqueness and data quality.
- **Schema mapping:** Map source fields to target structures using configurable mappings.
- **Data transformation:** Apply reusable, deterministic transformations to standardise and prepare records.
- **Data validation:** Apply configurable quality checks, identify invalid records and preserve rejected data for inspection.
- **Duplicate handling:** Identify duplicate records and apply controlled handling rules.
- **Database migration:** Transfer validated records into supported database destinations using parameterised, batched inserts.
- **Post-migration reconciliation:** Compare source and destination records, accounting for duplicate records and identifying missing records.
- **Migration reporting:** Present migration outcomes, record counts, failures and reconciliation results.
- **Export:** Generate a downloadable SQLite database containing migrated records.

## Pipeline Architecture

The application is organised around six processing stages:

| Stage | Purpose |
|---|---|
| 1. Ingestion | Load source datasets while preserving the original input. |
| 2. Data Profiling | Discover schemas, inspect data types and assess data quality. |
| 3. Schema Mapping | Define how source fields correspond to the target structure. |
| 4. Transformation | Apply configured transformations and standardisation rules. |
| 5. Validation | Evaluate records against validation rules and separate accepted and rejected data. |
| 6. Database Migration | Migrate validated records, reconcile destination data and generate migration reports. |

The processing engines are designed to remain independent of Streamlit. The interface provides workflow orchestration and presents the results of the underlying processing operations.

### Migration and Reconciliation

The migration engine uses parameterised SQL and batched insertion to transfer validated records into destination tables.

Its design includes:

- Configurable batch processing.
- Transaction management and rollback.
- Savepoint-based recovery when a batch fails.
- Individual record retries to isolate insertion failures.
- Record-level error reporting.
- Migration accounting to track attempted, migrated, failed and skipped records.

Post-migration reconciliation compares accepted source records against destination records. Duplicate-aware comparison ensures that repeated records are accounted for individually rather than treated as a single match.

The SQLite reconciliation implementation uses database-side comparison to avoid loading the entire destination dataset into application memory. Other supported database connectors use a generic reconciliation fallback.

**Important:** Only records accepted by the validation stage are eligible for migration. Rejected and quarantined records are not migrated.

## Database Connectivity

The connector architecture supports the following database destinations at the engine level:

- SQLite
- PostgreSQL
- MySQL
- Microsoft SQL Server
- Oracle Database

The current application workflow generates a SQLite database export. The connector architecture provides a foundation for extending the user interface to configure and execute migrations against the other supported database platforms.

## Initial Test Dataset

**Diabetes 130-US Hospitals (1999–2008)**

The initial development dataset is the Diabetes 130-US Hospitals dataset from the UCI Machine Learning Repository.

- Source: UCI Machine Learning Repository
- Records: 101,766 hospital encounters
- Files: `diabetic_data.csv` and `IDS_mapping.csv`
- Purpose: Testing ingestion, schema discovery, profiling, transformation, validation and migration workflows.

Original dataset: https://archive.ics.uci.edu/dataset/296/diabetes+130+us+hospitals+for+years+1999-2008

License: CC BY 4.0. Dataset attribution is retained.

Additional datasets can be used to exercise the platform's schema-agnostic processing capabilities.

## Technology Stack

| Area | Technologies |
|---|---|
| Language and data processing | Python, Pandas |
| Database connectivity | SQLAlchemy, SQLite, psycopg, PyMySQL, pyodbc, oracledb |
| File ingestion | OpenPyXL, xlrd, PyArrow, dbfread |
| Application interface | Streamlit |
| Visualisation | Plotly |
| Configuration | PyYAML, python-dotenv |
| AI integration | Google Gen AI SDK |
| Testing | Pytest |

## Project Structure

The repository separates the application interface, pipeline processing logic, configuration, tests and supporting resources.

```text
Reporting Pipeline Legacy Modernisation/
│
├── config/
│   └── datasets/
│
├── data/
│   ├── raw/
│   ├── staging/
│   ├── processed/
│   ├── quarantine/
│   └── exports/
│
├── src/
│   ├── pipeline/
│   │   ├── core/
│   │   ├── connectors/
│   │   ├── profiling/
│   │   ├── mapping/
│   │   ├── transformation/
│   │   ├── validation/
│   │   ├── storage/
│   │   ├── migration/
│   │   ├── lineage/
│   │   └── reporting/
│   │
│   └── ui/
│       └── pages/
│
├── tests/
├── docs/
├── logs/
├── app.py
├── requirements.txt
├── README.md
└── .gitignore
```

*The directory tree is a logical overview; retain the actual repository paths if individual modules are organised differently.*

## Setup

### 1. Clone the repository

```powershell
git clone <repository-url>
cd "Reporting Pipeline Legacy Modernisation"
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Some database drivers require additional system-level dependencies. In particular, `pyodbc` requires an appropriate installed ODBC driver for the target database.

### 4. Configure environment variables

If external services or database credentials are required, configure them through environment variables or a local `.env` file.

Do not commit credentials, API keys or other secrets to the repository.

## Run the Application

```powershell
python -m streamlit run app.py
```

## Testing

Run the automated test suite from the project root:

```powershell
pytest -v
```

To run the migration-specific tests:

```powershell
pytest tests/pipeline/migration -v
```

Test coverage should include successful migrations, failed record handling, transaction rollback, duplicate-aware reconciliation and record accounting.

## Design Principles

- **Industry-agnostic:** Avoid hardcoded assumptions about particular business domains.
- **Modular:** Keep ingestion, profiling, mapping, transformation, validation and migration components independently reusable.
- **Deterministic processing:** Use predictable Python processing rules for data transformations and validation.
- **Data preservation:** Retain original source data and preserve rejected records for inspection.
- **Controlled transformations:** Keep dataset-specific rules and mapping configuration separate from reusable processing logic.
- **Migration integrity:** Use transaction management, error isolation and reconciliation to verify migration outcomes.
- **Separation of concerns:** Keep processing engines independent of the Streamlit interface.
- **Extensibility:** Support additional data formats, connectors and transformation rules without redesigning the core pipeline.

## Project Status

The six-stage pipeline, migration workflow and post-migration reconciliation functionality have been implemented.

The project has been exercised using the initial UCI hospital dataset and additional migration test cases. Individual test results are used to verify record handling, migration integrity and reconciliation behaviour.

The repository is intended as a demonstration of modular data engineering, legacy data modernisation and database integration capabilities.