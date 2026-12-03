
import json

import streamlit as st
import streamlit.components.v1 as components
import pandas as pd

from src.ui.state import (
    consume_autoscroll,
    consume_page_scroll,
    navigate_to,
)


def _scroll_main_to_top():
    components.html(
        """
        <script>
            function scrollTop() {
                try {
                    const doc = window.parent.document;
                    const selectors = [
                        '[data-testid="stMain"]',
                        '[data-testid="stAppViewContainer"]',
                        'section.main'
                    ];

                    selectors.forEach(selector => {
                        const element = doc.querySelector(selector);
                        if (element) {
                            element.scrollTo({
                                top: 0,
                                behavior: "instant"
                            });
                        }
                    });

                    window.parent.scrollTo({
                        top: 0,
                        behavior: "instant"
                    });
                } catch (error) {
                    console.warn("Page-top scrolling failed.", error);
                }
            }

            setTimeout(scrollTop, 100);
            setTimeout(scrollTop, 300);
        </script>
        """,
        height=0,
    )


def _scroll_to_target(target_id, button_label):
    target_id_js = json.dumps(target_id)
    button_label_js = json.dumps(button_label)

    script = """
    <script>
        const targetId = __TARGET_ID__;
        const buttonLabel = __BUTTON_LABEL__;
        let attempts = 0;

        function scrollToTarget() {
            try {
                const doc = window.parent.document;
                const anchor = doc.getElementById(targetId);

                const buttons = Array.from(
                    doc.querySelectorAll(
                        '[data-testid="stButton"] button'
                    )
                );

                const button = buttons.find(
                    item => item.innerText.trim() === buttonLabel
                );

                const target = button || anchor;

                if (target) {
                    target.scrollIntoView({
                        behavior: "smooth",
                        block: "center"
                    });
                    return;
                }
            } catch (error) {
                console.warn("In-page autoscroll failed.", error);
            }

            if (++attempts < 25) {
                setTimeout(scrollToTarget, 150);
            }
        }

        setTimeout(scrollToTarget, 150);
    </script>
    """

    script = script.replace("__TARGET_ID__", target_id_js)
    script = script.replace("__BUTTON_LABEL__", button_label_js)

    components.html(script, height=0)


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

    if consume_page_scroll():
        _scroll_main_to_top()


def render_section_label(label):
    st.markdown(
        f'<div class="section-label">{label}</div>',
        unsafe_allow_html=True,
    )


def render_panel(title, description, details=None):
    detail_html = "".join(
        f'<p class="muted">{item}</p>'
        for item in (details or [])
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


def render_next_stage_button(label, destination):
    anchor_id = "next-stage-" + destination.lower().replace(" ", "-")

    st.markdown(
        f'<div id="{anchor_id}"></div>',
        unsafe_allow_html=True,
    )

    clicked = st.button(
        label,
        type="primary",
        use_container_width=True,
        key=f"continue_{destination.lower().replace(' ', '_')}",
    )

    if consume_autoscroll(destination):
        _scroll_to_target(anchor_id, label)

    if clicked:
        navigate_to(destination)
        st.rerun()


def render_profile_results(profile):
    if not isinstance(profile, dict):
        st.write(profile)
        return

    columns = profile.get("columns", {})

    total_missing = sum(
        details.get("missing_values", 0)
        for details in columns.values()
    )

    metrics = st.columns(4)

    metrics[0].metric(
        "Total Records",
        f"{profile.get('record_count', 0):,}",
    )
    metrics[1].metric(
        "Total Columns",
        f"{profile.get('column_count', 0):,}",
    )
    metrics[2].metric(
        "Duplicate Rows",
        f"{profile.get('duplicate_rows', 0):,}",
    )
    metrics[3].metric(
        "Missing Values",
        f"{total_missing:,}",
    )

    st.markdown("### Column-Level Profiling")

    for column, details in columns.items():
        with st.expander(str(column)):
            metric_columns = st.columns(3)

            metric_columns[0].metric(
                "Data Type",
                details.get("data_type", "Unknown"),
            )
            metric_columns[1].metric(
                "Missing Values",
                f"{details.get('missing_values', 0):,}",
            )
            metric_columns[2].metric(
                "Unique Values",
                f"{details.get('unique_values', 0):,}",
            )

            st.write(
                "**Missing Percentage:**",
                f"{details.get('missing_percentage', 0)}%",
            )
            st.write(
                "**Sample Values:**",
                details.get("sample_values", []),
            )

            if details.get("statistics"):
                st.markdown("**Numeric Statistics**")
                st.json(details["statistics"])


def render_dataset_explorer(dataframe, profile):
    preview_tab, schema_tab = st.tabs(
        ["Data Preview", "Schema Explorer"]
    )

    with preview_tab:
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
        schema_rows = [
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
            for column, details in profile.get("columns", {}).items()
        ]

        st.dataframe(
            pd.DataFrame(schema_rows),
            use_container_width=True,
            hide_index=True,
        )