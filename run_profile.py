
import json
import sys
import traceback
from pathlib import Path

from src.pipeline.connectors.csv_connector import CSVConnector
from src.pipeline.profiling.profiler import DataProfiler


ROOT = Path(__file__).resolve().parent

DATASET_PATH = (
    ROOT / "data" / "raw" /
    "diabetes_130_hospitals" / "diabetic_data.csv"
)

OUTPUT_PATH = (
    ROOT / "data" / "staging" / "diabetes_profile.json"
)


def main():
    print("=" * 60)
    print("REPORTING PIPELINE | DATA INGESTION AND PROFILING")
    print("=" * 60)

    print(f"\nProject root: {ROOT}")
    print(f"Python version: {sys.version.split()[0]}")
    print(f"Dataset: {DATASET_PATH}")

    # 1. Verify source file
    if not DATASET_PATH.is_file():
        raise FileNotFoundError(
            f"Dataset not found at: {DATASET_PATH}"
        )

    print("\n[1/4] Source dataset verified.")

    # 2. Ingest dataset
    connector = CSVConnector()
    dataframe = connector.read(str(DATASET_PATH))

    print("[2/4] Dataset ingestion successful.")
    print(f"      Records loaded: {len(dataframe):,}")
    print(f"      Columns detected: {len(dataframe.columns)}")

    # 3. Profile dataset
    profiler = DataProfiler()
    profile = profiler.profile(dataframe)

    print("[3/4] Dataset profiling successful.")

    # 4. Save profile
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            profile,
            file,
            indent=4,
            ensure_ascii=False
        )

    if not OUTPUT_PATH.is_file():
        raise RuntimeError("Profile report was not created.")

    print("[4/4] Profile report saved successfully.")

    # Summary
    print("\n" + "=" * 60)
    print("DATASET PROFILE SUMMARY")
    print("=" * 60)

    print(f"Records:        {profile['record_count']:,}")
    print(f"Columns:        {profile['column_count']}")
    print(f"Duplicate rows: {profile['duplicate_rows']:,}")

    print("\nCOLUMN OVERVIEW")
    print("-" * 60)

    for column, details in profile["columns"].items():
        print(
            f"{column:<30} "
            f"{details['data_type']:<12} "
            f"Missing: {details['missing_percentage']:>6.2f}%"
        )

    print("\n" + "=" * 60)
    print(f"Full report: {OUTPUT_PATH}")
    print("PIPELINE EXECUTION COMPLETED SUCCESSFULLY")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\nPIPELINE EXECUTION FAILED")
        print(f"Error: {error}")
        traceback.print_exc()
        sys.exit(1)