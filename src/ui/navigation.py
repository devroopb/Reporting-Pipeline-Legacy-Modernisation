
import json

import streamlit as st
import streamlit.components.v1 as components

from src.ui.state import (
    WORKSPACE_PAGES,
    clear_pipeline_results,
    consume_sidebar_scroll,
    get_stage_progress,
    get_stage_status,
    navigate_to,
)


def _scroll_sidebar(target):
    if not target:
        return

    stage = target.split("::", 1)[0]
    target_id = "stage-" + stage.lower().replace(" ", "-")

    target_id_js = json.dumps(target_id)

    script = """
    <script>
        const targetId = __TARGET_ID__;
        let attempts = 0;

        function scrollSidebar() {
            try {
                const doc = window.parent.document;
                const target = doc.getElementById(targetId);

                const container = doc.querySelector(
                    '[data-testid="stSidebarContent"]'
                );

                if (!target || !container) {
                    if (++attempts < 25) {
                        setTimeout(scrollSidebar, 150);
                    }
                    return;
                }

                const targetRect = target.getBoundingClientRect();
                const containerRect = container.getBoundingClientRect();

                container.scrollTo({
                    top: container.scrollTop +
                        targetRect.top -
                        containerRect.top -
                        container.clientHeight * 0.3,
                    behavior: "smooth"
                });

            } catch (error) {
                console.warn("Sidebar autoscroll failed.", error);

                if (++attempts < 25) {
                    setTimeout(scrollSidebar, 150);
                }
            }
        }

        setTimeout(scrollSidebar, 200);
    </script>
    """

    components.html(
        script.replace("__TARGET_ID__", target_id_js),
        height=0,
    )


def render_sidebar():
    with st.sidebar:
        st.markdown(
            """
            <div style="padding: 8px 0 20px 0; text-align: left;">
                <div style="
                    font-size: 23px;
                    font-weight: 750;
                    line-height: 1.2;
                ">
                    REPORTING PIPELINE
                </div>
                <div style="
                    font-size: 10px;
                    letter-spacing: 2px;
                    color: #B9D5EA;
                    margin-top: 5px;
                ">
                    LEGACY MODERNISATION
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        current_page = st.session_state["current_page"]

        st.markdown("### OVERVIEW")

        if st.button(
            "▦  Pipeline Overview",
            key="nav_overview",
            type="primary" if current_page == "Pipeline Overview" else "secondary",
            use_container_width=True,
        ):
            navigate_to("Pipeline Overview")
            st.rerun()

        st.button(
            "＋  Start New Pipeline Run",
            key="start_new_pipeline",
            type="primary",
            use_container_width=True,
            on_click=_start_new_run,
        )

        st.divider()
        st.markdown("### WORKSPACE")

        stage_status = get_stage_status()

        for page in WORKSPACE_PAGES:
            stage_id = "stage-" + page.lower().replace(" ", "-")

            # Stable anchor for sidebar autoscroll.
            st.markdown(
                f'<div id="{stage_id}"></div>',
                unsafe_allow_html=True,
            )

            active = current_page == page
            completed = stage_status.get(page, False)
            progress = get_stage_progress(page)

            prefix = "✓" if completed else ("●" if active else "○")

            if st.button(
                f"{prefix}  {page}",
                key=f"nav_{page.lower().replace(' ', '_')}",
                type="primary" if active else "secondary",
                use_container_width=True,
            ):
                navigate_to(page)
                st.rerun()

            st.progress(
                progress / 100,
                text=f"{progress}% complete",
            )

        # Consume the scroll request only after all stage anchors exist.
        _scroll_sidebar(consume_sidebar_scroll())

        st.divider()
        st.caption("Reporting Pipeline")
        st.caption("Legacy Data Modernisation")
        st.caption("Development build")


def _start_new_run():
    clear_pipeline_results()
    navigate_to("Ingestion")