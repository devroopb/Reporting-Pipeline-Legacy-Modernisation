REPORTING PIPELINE LEGACY MODERNISATION
Replacement files for ingestion boundary checks and validation

HOW TO APPLY
1. Extract this ZIP into the root of your existing project:
   Reporting Pipeline Legacy Modernisation/
2. Allow the files to overwrite matching paths.
3. The new file src/pipeline/core/boundary_checks.py and the two new tests
   will be added automatically.
4. Keep your existing .env file. It is intentionally NOT included here.
5. Run: pytest -q

FILES INCLUDED
- src/pipeline/core/boundary_checks.py
- src/pipeline/core/ingestion_engine.py
- src/pipeline/validation/ai_validation_analyser.py
- src/pipeline/validation/validation_engine.py
- src/ui/pages/ingestion.py
- src/ui/pages/validation.py
- src/ui/state.py
- tests/test_validation.py
- tests/test_boundary_checks.py
- tests/test_ingestion.py

BEHAVIOUR
- Ingestion performs lightweight structure, row-count, column, dtype and
  null-rate checks before profiling.
- High-null non-key source columns are warnings, not ingestion failures.
- Boundary checks ignore one isolated missing key value; dataset-level
  failure requires more than one affected row and a null rate above 5%.
- Full validation checks the mapped target fields and configured constraints.
- First duplicate is retained; later duplicates are quarantined.
- Gemini analysis is optional and user-triggered in the Validation page.
- Gemini suggestions are never applied unless explicitly approved.
- Approved cleaning is deterministic Python code and is recorded in the
  AI cleaning audit log.
- A final output boundary check runs before accepted and quarantined CSVs
  are saved.

NOTES
- Gemini API access was not live-tested in this environment. Keep GEMINI_API_KEY
  in your existing .env file.
- The test suite and Python syntax compilation were run against this bundle.
- Streamlit UI was not launched in this environment because Streamlit is not
  installed in the execution environment; install project requirements before
  running the app.
