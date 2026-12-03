
import streamlit as st

from src.ui.state import (
    WORKSPACE_PAGES,
    clear_pipeline_results,
    get_stage_status,
    navigate_to,
)


def render_sidebar():
    with st.sidebar:
        st.markdown(
            """
            <div style="padding: 12px 5px 20px 5px;">
                <div style="font-size: 24px; font-weight: 750;">
                    REPORTING PIPELINE
                </div>
                <div style="font-size: 11px; letter-spacing: 2px;
                            color: #B9D5EA;">
                    LEGACY MODERNISATION
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.button(
            "＋  Start New Pipeline Run",
            type="primary",
            use_container_width=True,
            on_click=_start_new_run,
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

        st.divider()
        st.markdown("### WORKSPACE")

        stage_status = get_stage_status()

        for page in WORKSPACE_PAGES:
            complete = stage_status[page]
            active = current_page == page
            prefix = "✓" if complete else ("●" if active else "○")

            if st.button(
                f"{prefix}  {page}",
                key=f"nav_{page.lower().replace(' ', '_')}",
                type="primary" if active else "secondary",
                use_container_width=True,
            ):
                navigate_to(page)
                st.rerun()

            segments = []

            for segment_index in range(6):
                if complete:
                    segment_class = "complete"
                elif active and segment_index == 0:
                    segment_class = "active"
                else:
                    segment_class = ""

                segments.append(
                    '<div class="sidebar-progress-segment '
                    f'{segment_class}"></div>'
                )

            st.markdown(
                f'<div class="sidebar-progress">{"".join(segments)}</div>',
                unsafe_allow_html=True,
            )

        st.divider()
        st.caption("Reporting Pipeline")
        st.caption("Legacy Data Modernisation")
        st.caption("Development build")


def _start_new_run():
    clear_pipeline_results()
    navigate_to("Ingestion")