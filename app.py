"""STUDYGENIUS AI — Intelligent Student Productivity Agent (Streamlit Entry Point)."""

import streamlit as st
from sqlalchemy import select

from agent.intelligent_agent import StudyGeniusAgent
from config import APP_NAME, ASSETS_DIR, DB_PATH, TAGLINE, VERSION
from database.db import init_database
from database.models import AgentDecision, Student
from modules import (
    render_activity_log,
    render_analytics,
    render_dashboard,
    render_profile,
    render_study_assistant,
    render_study_planner,
    render_task_manager,
)
from utils.helpers import safe_escape
from utils.sample_data import load_sample_data


st.set_page_config(
    page_title=f"{APP_NAME} — {TAGLINE}",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _load_css() -> None:
    css_path = ASSETS_DIR / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _bootstrap_app():
    is_fresh_db = not DB_PATH.exists()
    db = init_database()
    agent = StudyGeniusAgent(db)

    if is_fresh_db:
        student_id = load_sample_data(db)
        agent.run_agent_cycle(student_id, force_reschedule=True)
        st.session_state["student_id"] = student_id
    elif "student_id" not in st.session_state:
        with db.session_scope() as session:
            first_student = session.execute(select(Student).order_by(Student.id)).scalars().first()
            st.session_state["student_id"] = first_student.id if first_student else None
            if first_student:
                has_decisions = (
                    session.execute(
                        select(AgentDecision).where(AgentDecision.student_id == first_student.id)
                    )
                    .scalars()
                    .first()
                    is not None
                )
            else:
                has_decisions = True
        if st.session_state["student_id"] and not has_decisions:
            agent.run_agent_cycle(st.session_state["student_id"], force_reschedule=True)

    return db, agent


def main() -> None:
    _load_css()
    db, agent = _bootstrap_app()
    student_id = st.session_state.get("student_id")

    # Sidebar Navigation
    with st.sidebar:
        st.markdown(
            f"""
            <div class="brand-header">
                <div class="brand-title">{safe_escape(APP_NAME)}</div>
                <div class="brand-tagline">{safe_escape(TAGLINE)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        nav_items = [
            "Dashboard",
            "AI Decision & Planner",
            "Task Manager",
            "AI Study Assistant",
            "Performance Analytics",
            "Agent Activity Log",
            "Student Profile",
        ]
        selected_page = st.radio(
            "Navigation",
            nav_items,
            label_visibility="collapsed",
        )

        st.markdown("---")
        if student_id is not None:
            with db.session_scope() as session:
                active_student = session.get(Student, student_id)
            if active_student:
                cap = agent.memory.get_learned_session_cap(student_id)
                st.markdown(
                    f"""
                    <div class="sg-card" style="padding:0.85rem;">
                        <div style="font-size:0.75rem;color:#22D3EE;text-transform:uppercase;letter-spacing:0.06em;">Active Agent State</div>
                        <div style="font-weight:700;color:#F8FAFC;margin-top:0.2rem;">{safe_escape(active_student.name)}</div>
                        <div style="font-size:0.8rem;color:#94A3B8;margin-top:0.25rem;">
                            Daily Budget: <strong>{active_student.daily_study_hours:.1f}h</strong><br/>
                            Adaptive Block Cap: <strong>{cap} mins</strong><br/>
                            Preferred: <strong>{safe_escape(active_student.preferred_study_time.split(' ')[0])}</strong>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("No active student profile. Go to Student Profile to create one or load sample data.")

        st.caption(f"v{VERSION} • SQLite + Scikit-learn + Plotly")

    # Page Routing
    if selected_page == "Student Profile":
        render_profile(db, student_id)
    elif student_id is None:
        st.warning("No active student profile found. Redirecting to Student Profile setup.")
        render_profile(db, None)
    elif selected_page == "Dashboard":
        render_dashboard(db, agent, student_id)
    elif selected_page == "AI Decision & Planner":
        render_study_planner(db, agent, student_id)
    elif selected_page == "Task Manager":
        render_task_manager(db, agent, student_id)
    elif selected_page == "AI Study Assistant":
        render_study_assistant(agent, student_id)
    elif selected_page == "Performance Analytics":
        render_analytics(db, agent, student_id)
    elif selected_page == "Agent Activity Log":
        render_activity_log(agent, student_id)


if __name__ == "__main__":
    main()

