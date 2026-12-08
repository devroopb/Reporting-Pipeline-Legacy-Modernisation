from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.pipeline.core.boundary_checks import check_dataframe_boundary
from src.pipeline.validation import ValidationEngine, ValidationError
from src.ui.components import render_header, render_next_stage_button
from src.ui.state import (
    set_stage_milestone,
    request_autoscroll,
    consume_autoscroll,
)


DATA_DIRECTORIES = {
    "processed": Path("data/processed"),
    "quarantine": Path("data/quarantine"),
    "exports": Path("data/exports"),
}

FILE_DETAILS = {
    "validated_records": {
        "label": "Accepted Records",
        "mime": "text/csv",
    },
    "quarantined_records": {
        "label": "Quarantined Records",
        "mime": "text/csv",
    },
    "validation_issues": {
        "label": "Validation Issues",
        "mime": "text/csv",
    },
    "validation_warnings": {
        "label": "Validation Warnings",
        "mime": "text/csv",
    },
    "cleaning_log": {
        "label": "Cleaning Audit Log",
        "mime": "text/csv",
    },
    "validation_report": {
        "label": "Validation Report",
        "mime": "application/json",
    },
}

STATE_KEYS = [
    "validation_working_result",
    "validation_ai_analysis",
    "validation_ai_cleaning_log",
    "validation_result",
    "validation_saved_files",
    "validation_ai_round",
    "validation_ai_skipped",
    "validation_ai_retry_count",
    "validation_source_dataframe_id",
]


def _scroll_to_element(element_id):
    components.html(
        f"""
        <script>
            let attempts = 0;

            function scrollToTarget() {{
                const doc = window.parent.document;
                const target = doc.getElementById("{element_id}");

                if (target) {{
                    target.scrollIntoView({{
                        behavior: "smooth",
                        block: "start"
                    }});
                }} else if (++attempts < 40) {{
                    setTimeout(scrollToTarget, 150);
                }}
            }}

            requestAnimationFrame(() => {{
                setTimeout(scrollToTarget, 300);
            }});
        </script>
        """,
        height=0,
    )


def _reset_validation_state():
    for key in STATE_KEYS:
        st.session_state.pop(key, None)

    for key in list(st.session_state.keys()):
        if (
            key.startswith("approve_ai_rule_")
            or key.startswith("approve_all_gemini_fixes_")
            or key == "approve_all_gemini_fixes"
        ):
            st.session_state.pop(key, None)


def _initialise_working_result(transformation_result):
    working_result = dict(transformation_result)
    working_result["dataframe"] = (
        transformation_result["dataframe"].copy()
    )

    st.session_state["validation_working_result"] = working_result
    st.session_state["validation_ai_analysis"] = None
    st.session_state["validation_ai_cleaning_log"] = []
    st.session_state["validation_ai_round"] = 0
    st.session_state["validation_ai_skipped"] = False
    st.session_state["validation_ai_retry_count"] = 0


def _run_ai_analysis(dataframe, specification):
    try:
        engine = ValidationEngine(
            use_ai=True,
            ai_sample_size=50,
        )

        return engine.analyse_with_ai(
            dataframe,
            specification,
        )

    except Exception as error:
        return {
            "status": "unavailable",
            "dataset_assessment": (
                "Gemini analysis could not be completed. "
                "Your current dataset and previous cleaning changes "
                "have been preserved."
            ),
            "rules": [],
            "observations": [],
            "rule_count": 0,
            "error": str(error),
        }


def _record_completed_analysis(analysis):
    if analysis.get("status") == "completed":
        st.session_state["validation_ai_round"] = (
            st.session_state.get("validation_ai_round", 0) + 1
        )


def _rule_key(rule_id, round_number):
    return f"approve_ai_rule_{round_number}_{rule_id}"


def _select_all_key(round_number):
    return f"approve_all_gemini_fixes_{round_number}"


def _clear_rule_approvals(analysis, round_number):
    if analysis:
        for rule in analysis.get("rules", []):
            st.session_state.pop(
                _rule_key(rule["id"], round_number),
                None,
            )

    st.session_state.pop(
        _select_all_key(round_number),
        None,
    )


def _on_approve_all_changed(analysis, round_number):
    selected = st.session_state.get(
        _select_all_key(round_number),
        False,
    )

    for rule in analysis.get("rules", []):
        if rule.get("bulk_approvable", False):
            st.session_state[
                _rule_key(rule["id"], round_number)
            ] = selected


def _on_individual_rule_changed(analysis, round_number):
    selectable = [
        rule
        for rule in analysis.get("rules", [])
        if rule.get("bulk_approvable", False)
    ]

    st.session_state[_select_all_key(round_number)] = (
        bool(selectable)
        and all(
            st.session_state.get(
                _rule_key(rule["id"], round_number),
                False,
            )
            for rule in selectable
        )
    )


def _approved_rules_from_session(analysis, round_number):
    return [
        rule
        for rule in analysis.get("rules", [])
        if (
            st.session_state.get(
                _rule_key(rule["id"], round_number),
                False,
            )
            and rule.get("bulk_approvable", False)
        )
    ]


def _apply_selected_suggestions(selected_rules):
    working_result = st.session_state[
        "validation_working_result"
    ]

    specification = st.session_state[
        "active_transformation_specification"
    ]

    engine = ValidationEngine(use_ai=False)

    updated_result = engine.validate(
        working_result,
        specification,
        approved_ai_rules=selected_rules,
    )

    cleaned_dataframe = pd.concat(
        [
            updated_result["valid_data"],
            updated_result["rejected_data"],
        ]
    )

    cleaned_dataframe = cleaned_dataframe.loc[
        working_result["dataframe"].index
    ].copy()

    updated_working_result = dict(working_result)
    updated_working_result["dataframe"] = cleaned_dataframe

    st.session_state["validation_working_result"] = (
        updated_working_result
    )

    cleaning_log = updated_result.get("cleaning_log")

    if cleaning_log is not None and not cleaning_log.empty:
        existing_log = st.session_state.get(
            "validation_ai_cleaning_log",
            [],
        )

        existing_log.extend(
            cleaning_log.to_dict("records")
        )

        st.session_state["validation_ai_cleaning_log"] = existing_log

    applied_rules = updated_result.get("approved_ai_rules", [])

    ai_cleaning_log = (
        cleaning_log.copy()
        if cleaning_log is not None
        else pd.DataFrame()
    )

    if not ai_cleaning_log.empty and "rule_id" in ai_cleaning_log.columns:
        ai_cleaning_log = ai_cleaning_log[
            ai_cleaning_log["rule_id"].astype(str).str.startswith("AI")
            | ai_cleaning_log["rule_id"].astype(str).isin(
                [str(rule.get("id", "")) for rule in selected_rules]
            )
        ]

    changed_records = (
        len(ai_cleaning_log)
        if not ai_cleaning_log.empty
        else 0
    )

    return {
        "applied_rules": applied_rules,
        "applied_rule_count": len(applied_rules),
        "changed_records": changed_records,
        "cleaning_log": ai_cleaning_log,
    }


def _render_gemini_suggestions(analysis, round_number):
    st.markdown("### Gemini Cleaning Suggestions")

    if analysis.get("status") == "unavailable":
        st.warning(
            "Gemini could not complete its analysis. "
            + str(analysis.get("error", ""))
        )
        return []

    if analysis.get("status") != "completed":
        st.info("Generate AI suggestions to begin.")
        return []

    rules = analysis.get("rules", [])

    st.write(
        analysis.get(
            "dataset_assessment",
            "Review the suggested changes below.",
        )
    )

    observations = analysis.get("observations", [])

    if observations:
        with st.expander("Dataset observations"):
            for observation in observations:
                st.write(f"• {observation}")

    if not rules:
        return []

    selectable_rules = [
        rule
        for rule in rules
        if rule.get("bulk_approvable", False)
    ]

    for rule in rules:
        st.session_state.setdefault(
            _rule_key(rule["id"], round_number),
            False,
        )

    if selectable_rules:
        st.checkbox(
            "Select All",
            key=_select_all_key(round_number),
            on_change=_on_approve_all_changed,
            args=(analysis, round_number),
        )

    for rule in rules:
        rule_id = rule["id"]
        supported = rule.get("bulk_approvable", False)

        with st.container(border=True):
            checkbox_col, details_col = st.columns([1, 10])

            with checkbox_col:
                st.checkbox(
                    "Select",
                    key=_rule_key(rule_id, round_number),
                    label_visibility="collapsed",
                    disabled=not supported,
                    on_change=_on_individual_rule_changed,
                    args=(analysis, round_number),
                )

            with details_col:
                st.markdown(
                    f"**{rule.get('name', 'Suggested fix')}**"
                    f" · `{rule.get('field', 'Unknown field')}`"
                )

                st.write(rule.get("description", ""))

                if rule.get("evidence"):
                    st.caption(
                        f"Evidence: {rule['evidence']}"
                    )

                st.caption(
                    f"Confidence: "
                    f"{float(rule.get('confidence', 0)):.0%}"
                )

                if not supported:
                    st.caption(
                        "This suggestion is not supported for automatic application."
                    )

    selected_rules = _approved_rules_from_session(
        analysis,
        round_number,
    )

    st.caption(
        f"{len(selected_rules)} of "
        f"{len(selectable_rules)} suggestions selected."
    )

    return selected_rules


def _render_metrics(dataframe, specification):
    target_schema = specification.get("target_schema", [])
    target_field_count = len(target_schema)

    cleaning_log = st.session_state.get(
        "validation_ai_cleaning_log",
        [],
    )

    result = st.session_state.get("validation_result")

    if result is not None:
        final_cleaning_log = result.get("cleaning_log")

        cleaned_count = (
            len(final_cleaning_log)
            if final_cleaning_log is not None
            else 0
        )

        accepted_count = len(result.get("valid_data", []))
        quarantined_count = len(result.get("rejected_data", []))
        issues_count = len(result.get("issues", []))
        warnings_count = len(result.get("warnings", []))

        reconciliation = (
            "Passed"
            if result["summary"].get("reconciliation_passed")
            else "Failed"
        )
    else:
        cleaned_count = len(cleaning_log)
        accepted_count = "—"
        quarantined_count = "—"
        issues_count = "—"
        warnings_count = "—"
        reconciliation = "—"

    st.markdown("### Validation Metrics")

    row_one = st.columns(3)

    row_one[0].metric(
        "Transformed Records",
        f"{len(dataframe):,}",
    )

    row_one[1].metric(
        "Target Fields",
        f"{target_field_count:,}",
    )

    row_one[2].metric(
        "AI Cleaning Analyses",
        f"{st.session_state.get('validation_ai_round', 0):,}",
    )

    row_two = st.columns(3)

    row_two[0].metric(
        "Cleaned",
        f"{cleaned_count:,}",
    )

    row_two[1].metric(
        "Accepted Records",
        f"{accepted_count:,}" if isinstance(accepted_count, int) else accepted_count,
    )

    row_two[2].metric(
        "Quarantined Records",
        f"{quarantined_count:,}" if isinstance(quarantined_count, int) else quarantined_count,
    )

    row_three = st.columns(3)

    row_three[0].metric(
        "Validation Issues",
        f"{issues_count:,}" if isinstance(issues_count, int) else issues_count,
    )

    row_three[1].metric(
        "Warnings",
        f"{warnings_count:,}" if isinstance(warnings_count, int) else warnings_count,
    )

    row_three[2].metric(
        "Reconciliation",
        reconciliation,
    )


def _render_issue_breakdown(issues):
    st.markdown("### Quarantine Issue Breakdown")

    if issues is None or issues.empty:
        st.success("No validation issues were recorded.")
        return

    breakdown = (
        issues["issue_type"]
        .fillna("Unclassified")
        .astype(str)
        .value_counts()
        .rename_axis("Issue Type")
        .reset_index(name="Issue Count")
    )

    total = int(breakdown["Issue Count"].sum())

    breakdown["Percentage"] = (
        breakdown["Issue Count"] / total * 100
    ).round(2)

    st.caption(
        f"{total:,} issues across quarantined records. "
        "A single record may have more than one issue."
    )

    st.dataframe(
        breakdown,
        use_container_width=True,
        hide_index=True,
    )


def _render_warning_summary(warnings):
    st.markdown("### Validation Warnings")

    if warnings is None or warnings.empty:
        st.success("No warnings were identified.")
        return

    if not {"field", "warning_type"}.issubset(warnings.columns):
        with st.expander(f"View all {len(warnings):,} warnings"):
            st.dataframe(
                warnings,
                use_container_width=True,
                hide_index=True,
            )
        return

    summary = (
        warnings.assign(
            _field=warnings["field"].fillna("General").astype(str),
            _type=warnings["warning_type"].fillna("Unclassified").astype(str),
        )
        .groupby(["_field", "_type"], dropna=False)
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
    )

    for _, group in summary.iterrows():
        field = group["_field"]
        warning_type = group["_type"]
        count = int(group["count"])

        matching = warnings[
            warnings["field"].fillna("General").astype(str).eq(field)
            & warnings["warning_type"].fillna("Unclassified").astype(str).eq(
                warning_type
            )
        ]

        with st.expander(
            f"{field} · {warning_type} ({count:,})"
        ):
            columns = [
                column
                for column in (
                    "row_index",
                    "field",
                    "value",
                    "warning",
                    "warning_type",
                    "warning_code",
                )
                if column in matching.columns
            ]

            st.dataframe(
                matching[columns],
                use_container_width=True,
                hide_index=True,
            )


def _save_validation_results(result):
    final_check = check_dataframe_boundary(
        result["valid_data"],
        stage="final_output",
        expected_columns=result.get("target_columns", []),
        expected_row_count=result["summary"]["valid_records"],
        key_columns=result.get("required_columns", []),
        max_key_null_rate=0.05,
        allow_empty=True,
    )

    quarantine_check = check_dataframe_boundary(
        result["rejected_data"],
        stage="quarantine_output",
        expected_columns=result.get("target_columns", []),
        expected_row_count=result["summary"]["rejected_records"],
        allow_empty=True,
    )

    result["final_output_check"] = {
        "accepted_records": final_check,
        "quarantined_records": quarantine_check,
        "status": "passed",
    }

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    for directory in DATA_DIRECTORIES.values():
        directory.mkdir(parents=True, exist_ok=True)

    paths = {
        "validated_records": (
            DATA_DIRECTORIES["processed"]
            / f"validated_records_{timestamp}.csv"
        ),
        "quarantined_records": (
            DATA_DIRECTORIES["quarantine"]
            / f"quarantined_records_{timestamp}.csv"
        ),
        "validation_issues": (
            DATA_DIRECTORIES["quarantine"]
            / f"validation_issues_{timestamp}.csv"
        ),
        "validation_warnings": (
            DATA_DIRECTORIES["exports"]
            / f"validation_warnings_{timestamp}.csv"
        ),
        "cleaning_log": (
            DATA_DIRECTORIES["exports"]
            / f"cleaning_log_{timestamp}.csv"
        ),
        "validation_report": (
            DATA_DIRECTORIES["exports"]
            / f"validation_report_{timestamp}.json"
        ),
    }

    result["valid_data"].to_csv(
        paths["validated_records"],
        index=True,
        index_label="row_index",
    )

    result["rejected_data"].to_csv(
        paths["quarantined_records"],
        index=True,
        index_label="row_index",
    )

    result["issues"].to_csv(
        paths["validation_issues"],
        index=False,
    )

    result["warnings"].to_csv(
        paths["validation_warnings"],
        index=False,
    )

    result["cleaning_log"].to_csv(
        paths["cleaning_log"],
        index=False,
    )

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "summary": result["summary"],
        "final_output_check": result["final_output_check"],
        "ai_analysis": result.get("ai_analysis", {}),
        "approved_ai_rules": result.get("approved_ai_rules", []),
        "files": {
            key: str(path)
            for key, path in paths.items()
            if key != "validation_report"
        },
    }

    paths["validation_report"].write_text(
        json.dumps(report, indent=4, default=str),
        encoding="utf-8",
    )

    return paths


def _render_saved_files(paths):
    st.markdown("### Saved Files")

    for key, path in paths.items():
        st.write(
            f"**{FILE_DETAILS[key]['label']}:** `{path}`"
        )

    st.markdown("### Download Validation Outputs")

    columns = st.columns(2)

    for index, (key, path) in enumerate(paths.items()):
        with columns[index % 2]:
            st.download_button(
                label=f"Download {FILE_DETAILS[key]['label']}",
                data=Path(path).read_bytes(),
                file_name=Path(path).name,
                mime=FILE_DETAILS[key]["mime"],
                use_container_width=True,
                key=f"download_validation_{key}",
            )


def render():
    render_header(
        "Data Validation",
        "Review AI cleaning suggestions before running full data validation.",
        eyebrow="WORKSPACE / 05 VALIDATION",
    )

    transformation_result = st.session_state.get(
        "transformation_result"
    )

    specification = st.session_state.get(
        "active_transformation_specification"
    )

    if (
        transformation_result is None
        or specification is None
    ):
        st.warning(
            "A completed transformation and its mapping specification "
            "are required before validation can begin."
        )

        render_next_stage_button(
            "Return to Transformation →",
            "Transformation",
        )
        return

    source_dataframe = transformation_result.get("dataframe")

    if not isinstance(source_dataframe, pd.DataFrame):
        st.error(
            "The transformation result does not contain a valid DataFrame."
        )
        return

    source_dataframe_id = id(source_dataframe)

    previous_source_id = st.session_state.get(
        "validation_source_dataframe_id"
    )

    if previous_source_id != source_dataframe_id:
        _reset_validation_state()

        st.session_state["validation_source_dataframe_id"] = (
            source_dataframe_id
        )

    if st.session_state.get("validation_working_result") is None:
        _initialise_working_result(transformation_result)

    working_result = st.session_state[
        "validation_working_result"
    ]

    dataframe = working_result["dataframe"]

    _render_metrics(dataframe, specification)

    st.divider()

    st.markdown("### AI-Assisted Cleaning")

    st.caption(
        "Gemini reviews a sample of the transformed dataset and proposes "
        "evidence-based normalisation rules for categories, dates, "
        "numeric and monetary values, and placeholders where safe. "
        "Review and select the changes you approve. Gemini is not called "
        "again after applying the suggestions."
    )

    analysis = st.session_state.get(
        "validation_ai_analysis"
    )

    if analysis is None:
        if st.button(
            "Get AI Suggestions",
            type="primary",
            use_container_width=True,
            key="get_ai_suggestions",
        ):
            with st.spinner(
                "Gemini is reviewing the transformed dataset..."
            ):
                analysis = _run_ai_analysis(
                    dataframe,
                    specification,
                )

            _record_completed_analysis(analysis)

            st.session_state["validation_ai_analysis"] = analysis
            st.session_state["validation_ai_skipped"] = False
            st.session_state["validation_ai_retry_count"] = 0

            request_autoscroll("validation_suggestions")
            st.rerun()

        st.info(
            "Generate AI suggestions before proceeding to final validation."
        )
        return

    st.markdown(
        '<div id="validation-suggestions"></div>',
        unsafe_allow_html=True,
    )

    ai_skipped = st.session_state.get(
        "validation_ai_skipped",
        False,
    )

    selected_rules = []

    if ai_skipped:
        st.info(
            "AI-assisted cleaning was skipped. You can proceed directly "
            "to deterministic data validation."
        )

    else:
        current_round = st.session_state.get(
            "validation_ai_round",
            0,
        )

        selected_rules = _render_gemini_suggestions(
            analysis,
            current_round,
        )

        if (
            analysis.get("status") == "completed"
            and analysis.get("rules")
        ):
            cleaning_col, skip_col = st.columns(2)

            with cleaning_col:
                apply_clicked = st.button(
                    "Apply Approved Suggestions",
                    type="primary",
                    use_container_width=True,
                    disabled=not selected_rules,
                    key="apply_selected_ai_suggestions",
                )

            with skip_col:
                skip_clicked = st.button(
                    "Skip",
                    use_container_width=True,
                    key="skip_ai_cleaning",
                )

            if skip_clicked:
                _clear_rule_approvals(
                    analysis,
                    current_round,
                )

                st.session_state["validation_ai_skipped"] = True

                st.session_state.pop(
                    "validation_result",
                    None,
                )

                st.session_state.pop(
                    "validation_saved_files",
                    None,
                )

                request_autoscroll("validation_suggestions")
                st.rerun()

            if apply_clicked:
                try:
                    with st.spinner(
                        "Applying all approved AI cleaning suggestions..."
                    ):
                        application_result = (
                            _apply_selected_suggestions(selected_rules)
                        )

                    applied_rule_count = application_result[
                        "applied_rule_count"
                    ]
                    changed_records = application_result[
                        "changed_records"
                    ]

                    _clear_rule_approvals(
                        analysis,
                        current_round,
                    )

                    if applied_rule_count and changed_records:
                        assessment = (
                            f"Successfully applied {applied_rule_count} "
                            "approved cleaning rules. The dataset is "
                            "ready for deterministic validation."
                        )
                    elif applied_rule_count:
                        assessment = (
                            f"Successfully applied {applied_rule_count} "
                            "approved cleaning rules. The dataset is "
                            "ready for deterministic validation."
                        )
                    else:
                        assessment = (
                            "The selected suggestions did not produce "
                            "any changes. The dataset is ready for "
                            "deterministic validation."
                        )

                    st.session_state["validation_ai_analysis"] = {
                        "status": "completed",
                        "dataset_assessment": assessment,
                        "rules": [],
                        "observations": analysis.get(
                            "observations",
                            [],
                        ),
                        "rule_count": 0,
                        "cleaning_applied": bool(applied_rule_count),
                        "applied_rule_count": applied_rule_count,
                        "changed_record_count": changed_records,
                        "applied_rules": application_result[
                            "applied_rules"
                        ],
                    }

                    st.session_state["validation_ai_skipped"] = False

                    st.session_state.pop(
                        "validation_result",
                        None,
                    )

                    st.session_state.pop(
                        "validation_saved_files",
                        None,
                    )

                    request_autoscroll("validation_suggestions")
                    st.rerun()

                except Exception as error:
                    st.error(
                        f"Could not apply the selected suggestions: {error}"
                    )

        elif (
            analysis.get("status") == "completed"
            and not analysis.get("rules")
        ):
            if analysis.get("cleaning_applied"):
                st.success(
                    f"Successfully applied "
                    f"{analysis.get('applied_rule_count', 0)} "
                    "approved cleaning rules."
                )

            elif analysis.get("applied_rule_count", 0):
                st.info(
                    analysis.get(
                        "dataset_assessment",
                        "Approved rules were processed without changing values.",
                    )
                )

            else:
                observations = analysis.get("observations", [])

                if observations:
                    st.warning(
                        "Gemini identified data-quality concerns, but did "
                        "not produce any safely applicable cleaning rules. "
                        "No AI-assisted changes have been applied."
                    )
                else:
                    st.info(
                        "Gemini did not identify any supported cleaning "
                        "rules. No AI-assisted changes have been applied."
                    )

        elif analysis.get("status") == "unavailable":
            retry_col, skip_col = st.columns(2)

            with retry_col:
                retry_clicked = st.button(
                    "Retry Gemini Analysis",
                    type="primary",
                    use_container_width=True,
                    key="retry_gemini_analysis",
                )

            with skip_col:
                skip_clicked = st.button(
                    "Skip AI Cleaning",
                    use_container_width=True,
                    key="skip_unavailable_ai_cleaning",
                )

            if retry_clicked:
                st.session_state["validation_ai_retry_count"] = (
                    st.session_state.get(
                        "validation_ai_retry_count",
                        0,
                    ) + 1
                )

                with st.spinner(
                    "Retrying Gemini analysis..."
                ):
                    retried_analysis = _run_ai_analysis(
                        dataframe,
                        specification,
                    )

                _record_completed_analysis(retried_analysis)

                st.session_state["validation_ai_analysis"] = (
                    retried_analysis
                )

                request_autoscroll("validation_suggestions")
                st.rerun()

            if skip_clicked:
                st.session_state["validation_ai_skipped"] = True

                st.session_state.pop(
                    "validation_result",
                    None,
                )

                st.session_state.pop(
                    "validation_saved_files",
                    None,
                )

                request_autoscroll("validation_suggestions")
                st.rerun()

    st.divider()

    st.markdown("### Final Data Validation")

    st.caption(
        "Run deterministic schema, required-field, type, constraint, "
        "duplicate and reconciliation checks on the reviewed dataset."
    )

    analysis = st.session_state.get(
        "validation_ai_analysis"
    )

    ai_finished = (
        analysis is not None
        and analysis.get("status") == "completed"
        and not analysis.get("rules")
    )

    ai_skipped = st.session_state.get(
        "validation_ai_skipped",
        False,
    )

    can_validate = ai_finished or ai_skipped

    if st.button(
        "Run Data Validation",
        type="primary",
        use_container_width=True,
        disabled=not can_validate,
        key="run_data_validation",
    ):
        try:
            final_transformation_result = dict(
                transformation_result
            )

            final_transformation_result["dataframe"] = (
                dataframe.copy()
            )

            engine = ValidationEngine(use_ai=False)

            with st.spinner(
                "Running full deterministic validation..."
            ):
                result = engine.validate(
                    final_transformation_result,
                    specification,
                    approved_ai_rules=[],
                    ai_analysis=analysis,
                )

            ai_log = st.session_state.get(
                "validation_ai_cleaning_log",
                [],
            )

            if ai_log:
                result["cleaning_log"] = pd.concat(
                    [
                        result["cleaning_log"],
                        pd.DataFrame(ai_log),
                    ],
                    ignore_index=True,
                )

            result["summary"]["cleaned_value_count"] = len(
                result["cleaning_log"]
            )

            result["summary"]["automatic_whitespace_cleaning_count"] = (
                int(
                    result["cleaning_log"]["rule_id"]
                    .astype(str)
                    .eq("AUTO_TRIM_WHITESPACE")
                    .sum()
                )
                if (
                    not result["cleaning_log"].empty
                    and "rule_id" in result["cleaning_log"].columns
                )
                else 0
            )

            updated_transformation_result = dict(
                transformation_result
            )

            updated_transformation_result["dataframe"] = (
                dataframe.copy()
            )

            st.session_state["transformation_result"] = (
                updated_transformation_result
            )

            st.session_state["validation_source_dataframe_id"] = id(
                updated_transformation_result["dataframe"]
            )

            st.session_state["validation_result"] = result

            st.session_state.pop(
                "validation_saved_files",
                None,
            )

            request_autoscroll("validation_results")
            set_stage_milestone(
                "Validation",
                "validation_completed",
            )

            st.rerun()

        except ValidationError as error:
            st.error(
                f"Validation could not be completed: {error}"
            )

        except Exception as error:
            st.error(
                f"Unexpected validation error: {error}"
            )

    result = st.session_state.get("validation_result")

    if result is None:
        if consume_autoscroll("validation_suggestions"):
            _scroll_to_element("validation-suggestions")
        return

    st.divider()

    st.markdown(
        '<div id="validation-results"></div>',
        unsafe_allow_html=True,
    )

    st.markdown("### Validation Results")

    summary = result["summary"]

    if summary["reconciliation_passed"]:
        st.success(
            "Reconciliation passed. Every transformed record is accounted "
            "for as either accepted or quarantined."
        )
    else:
        st.error(
            "Reconciliation failed. Review the results before proceeding."
        )

    if summary.get("threshold_exceeded"):
        st.warning(
            f"The quarantined rate ({summary['rejected_rate']:.1%}) "
            f"exceeds the configured review threshold "
            f"({summary['maximum_rejected_rate']:.1%}). "
            "Review the quarantine before migration."
        )

    _render_issue_breakdown(
        result.get("issues")
    )

    _render_warning_summary(
        result.get("warnings")
    )

    with st.expander(
        "View accepted records",
        expanded=True,
    ):
        st.dataframe(
            result["valid_data"].head(100),
            use_container_width=True,
        )

    with st.expander("View quarantined records"):
        if result["rejected_data"].empty:
            st.success("No records were quarantined.")
        else:
            st.dataframe(
                result["rejected_data"].head(100),
                use_container_width=True,
            )

    with st.expander("View validation issues"):
        if result["issues"].empty:
            st.success(
                "No validation issues were identified."
            )
        else:
            st.dataframe(
                result["issues"],
                use_container_width=True,
                hide_index=True,
            )

    with st.expander("View complete validation warnings"):
        if result["warnings"].empty:
            st.success("No warnings were identified.")
        else:
            st.dataframe(
                result["warnings"],
                use_container_width=True,
                hide_index=True,
            )

    with st.expander("View cleaning audit log"):
        if result["cleaning_log"].empty:
            st.caption(
                "No cleaning transformations were recorded."
            )
        else:
            st.dataframe(
                result["cleaning_log"],
                use_container_width=True,
                hide_index=True,
            )

    st.divider()

    st.markdown("### Export & Save Validation Results")

    st.caption(
        "The final output contract check runs before the accepted "
        "dataset and validation artefacts are saved."
    )

    if st.button(
        "Save & Export All Results",
        type="primary",
        use_container_width=True,
        key="save_validation_results",
    ):
        try:
            with st.spinner(
                "Checking final output and saving results..."
            ):
                saved_paths = _save_validation_results(result)

            st.session_state["validation_saved_files"] = {
                key: str(path)
                for key, path in saved_paths.items()
            }

            set_stage_milestone(
                "Validation",
                "results_saved",
            )

            request_autoscroll(
                "validation_saved_files"
            )

            st.rerun()

        except Exception as error:
            st.error(
                f"Could not save validation results: {error}"
            )

    if consume_autoscroll("validation_suggestions"):
        _scroll_to_element("validation-suggestions")

    if consume_autoscroll("validation_results"):
        _scroll_to_element("validation-results")

    saved_files = st.session_state.get(
        "validation_saved_files"
    )

    if saved_files:
        st.markdown(
            '<div id="validation-saved-files"></div>',
            unsafe_allow_html=True,
        )

        if consume_autoscroll("validation_saved_files"):
            _scroll_to_element("validation-saved-files")

        st.success(
            "Final output checks passed. Validation outputs were saved."
        )

        final_check = result.get(
            "final_output_check",
            {},
        )

        accepted_check = final_check.get(
            "accepted_records",
            {},
        )

        quarantine_check = final_check.get(
            "quarantined_records",
            {},
        )

        st.caption(
            f"Accepted records: "
            f"{accepted_check.get('row_count', 0):,} · "
            f"Quarantined records: "
            f"{quarantine_check.get('row_count', 0):,}"
        )

        _render_saved_files(saved_files)

        st.divider()

        st.markdown("### Next Stage")

        st.success(
            "Accepted records are ready for database migration."
        )

        render_next_stage_button(
            "Continue to Database Migration →",
            "Database Migration",
        )