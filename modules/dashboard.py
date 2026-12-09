"""Module 1: Main Academic Productivity Dashboard."""

from datetime import date

import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import select

from agent.intelligent_agent import StudyGeniusAgent
from database.db import DatabaseManager
from database.models import PerformanceRecord
from modules.ui_components import (
    apply_dark_plotly_layout,
    priority_badge_html,
    render_empty_state,
    render_metric_card,
)
from utils.helpers import format_countdown, format_hours, safe_escape


def render_dashboard(
    db: DatabaseManager, agent: StudyGeniusAgent, student_id: int
) -> None:
    """Render Module 1: KPI overview, AI daily recommendation, today's schedule, and deadlines."""
    state = agent.perceive_state(student_id)
    if state is None:
        render_empty_state(
            "No Student Profile Active",
            "Go to Student Profile in the sidebar to create your profile or load realistic sample data.",
        )
        return

    prog = state.progress
    prioritized = state.prioritized_tasks
    best_task = prioritized[0] if prioritized else None

    # Action bar
    top_left, top_right = st.columns([3, 1.4])
    with top_left:
        st.markdown(
            f"### Welcome back, {safe_escape(state.student.name)}  "
            f"\n<span style='color:#94A3B8;font-size:0.9rem;'>Goal: {safe_escape(state.student.academic_goal)}</span>",
            unsafe_allow_html=True,
        )
    with top_right:
        b1, b2 = st.columns(2)
        with b1:
            if st.button("Run AI Agent", type="primary", use_container_width=True):
                result = agent.run_agent_cycle(student_id, force_reschedule=True)
                st.session_state["last_agent_cycle"] = result
                st.toast("AI Agent completed analysis & updated schedule.", icon="✅")
                st.rerun()
        with b2:
            if st.button("Adaptive Check", use_container_width=True):
                adapt = agent.decision_engine.reschedule_incomplete_tasks(student_id)
                st.toast(
                    f"Adaptive check done ({adapt['schedule_summary']['study_slots_created']} slots).",
                    icon="🔄",
                )
                st.rerun()

    # AI Recommendation Hero Banner
    if best_task:
        block_mins = min(
            state.learned_session_cap,
            max(30, int(round(best_task.remaining_hours * 60))),
        )
        st.markdown(
            f"""
            <div class="sg-hero">
                <div class="sg-hero-eyebrow">&#9889; AI Agent Next Best Action &bull; Autonomous Decision</div>
                <div class="sg-hero-title">
                    Study Next: {safe_escape(best_task.title)} ({safe_escape(best_task.subject_name)})
                    &nbsp;{priority_badge_html(best_task.priority_label)}
                </div>
                <p class="sg-hero-body">
                    <strong>Recommended Block:</strong> {block_mins} minutes ({format_hours(best_task.remaining_hours)} total remaining) &bull;
                    <strong>Due:</strong> {safe_escape(format_countdown(best_task.deadline))}<br/>
                    <strong>Why the agent selected this:</strong> {safe_escape(best_task.explanation)}
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div class="sg-hero">
                <div class="sg-hero-eyebrow">&#10003; All Clear</div>
                <div class="sg-hero-title">Zero Pending Tasks Remaining</div>
                <p class="sg-hero-body">All tracked tasks are completed! Add new assignments or exams in Task Manager to let StudyGenius AI generate a fresh schedule.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Top KPI Row
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_metric_card("Total Tasks", str(prog["total_tasks"]), f"{len(state.subjects)} active subjects")
    with c2:
        render_metric_card("Completed", str(prog["completed_count"]), "Logged in history")
    with c3:
        render_metric_card("Pending", str(prog["pending_count"]), f"{prog['pending_hours']} hrs remaining")
    with c4:
        render_metric_card(
            "Completion",
            f"{prog['completion_pct']}%",
            f"Avg productivity {prog['avg_productivity']}%",
        )
    with c5:
        urgent_count = sum(1 for t in prioritized if t.is_urgent)
        render_metric_card(
            "Weekly Study",
            f"{prog['weekly_studied_hours']}h",
            f"{urgent_count} urgent deadline(s)",
        )

    st.markdown("")
    left_col, right_col = st.columns([1.25, 1.0])

    # Today's Study Schedule with real Complete / Missed controls
    with left_col:
        st.markdown('<div class="sg-section-title">Today\'s Study Schedule</div>', unsafe_allow_html=True)
        today_slots = state.today_schedule
        if not today_slots:
            render_empty_state(
                "No Timetable Generated for Today",
                "Click 'Run AI Agent' above to automatically build today's optimized study blocks.",
            )
        else:
            for slot in today_slots:
                is_break = slot.slot_type == "Break"
                title = "Restorative Break" if is_break else (slot.task.title if slot.task else "Study Block")
                subj_label = "" if is_break else (slot.task.subject.name if slot.task and slot.task.subject else "")
                status_icon = {"Completed": "✅", "Missed": "⚠️", "Scheduled": "🕒"}.get(slot.status, "🕒")

                row_css = "sg-slot-row sg-slot-break" if is_break else "sg-slot-row"
                st.markdown(
                    f"""
                    <div class="{row_css}">
                        <div>
                            <div style="font-weight:600;color:#F8FAFC;">
                                {safe_escape(slot.start_time)} - {safe_escape(slot.end_time)} &bull; {safe_escape(title)}
                            </div>
                            <div style="font-size:0.82rem;color:#94A3B8;">
                                {safe_escape(subj_label + ' | ' if subj_label else '')}{slot.duration_minutes} mins &bull; Status: {status_icon} {safe_escape(slot.status)}
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if not is_break and slot.task_id and slot.status == "Scheduled":
                    btn_a, btn_b, _ = st.columns([1, 1, 2.2])
                    with btn_a:
                        if st.button("Complete", key=f"dash_done_{slot.id}", use_container_width=True):
                            res = agent.record_task_outcome(
                                student_id=student_id,
                                task_id=slot.task_id,
                                outcome="completed",
                                actual_hours=round(slot.duration_minutes / 60.0, 2),
                                schedule_id=slot.id,
                            )
                            st.toast(res["message"], icon="✅")
                            st.rerun()
                    with btn_b:
                        if st.button("Missed", key=f"dash_miss_{slot.id}", use_container_width=True):
                            res = agent.record_task_outcome(
                                student_id=student_id,
                                task_id=slot.task_id,
                                outcome="missed",
                                actual_hours=round(slot.duration_minutes / 60.0, 2),
                                schedule_id=slot.id,
                            )
                            st.toast(res["message"], icon="🔄")
                            st.rerun()

    # Right column: Upcoming Deadlines & Weekly Productivity Trend
    with right_col:
        st.markdown('<div class="sg-section-title">Upcoming Deadlines</div>', unsafe_allow_html=True)
        if not prioritized:
            render_empty_state("No Upcoming Deadlines", "You have no pending deadlines.")
        else:
            for item in prioritized[:5]:
                st.markdown(
                    f"""
                    <div class="sg-card" style="padding:0.85rem 1rem;margin-bottom:0.6rem;">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;">
                            <span style="font-weight:600;color:#F8FAFC;">{safe_escape(item.title)}</span>
                            {priority_badge_html(item.priority_label)}
                        </div>
                        <div style="font-size:0.82rem;color:#94A3B8;margin-top:0.3rem;">
                            {safe_escape(item.subject_name)} &bull; {safe_escape(item.task_type)} &bull;
                            Due {safe_escape(item.deadline.strftime('%b %d, %I:%M %p'))} ({safe_escape(format_countdown(item.deadline))}) &bull;
                            Score: <strong style="color:#E2E8F0;">{item.priority_score:.1f}</strong>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        st.markdown('<div class="sg-section-title">Weekly Productivity Trend</div>', unsafe_allow_html=True)
        with db.session_scope() as session:
            perf_rows = list(
                session.execute(
                    select(PerformanceRecord)
                    .where(PerformanceRecord.student_id == student_id)
                    .order_by(PerformanceRecord.record_date)
                ).scalars().all()
            )
        if perf_rows:
            recent = perf_rows[-7:]
            fig = go.Figure()
            fig.add_trace(
                go.Bar(
                    x=[r.record_date.strftime("%a %d") for r in recent],
                    y=[r.studied_hours for r in recent],
                    name="Studied Hours",
                    marker_color="#6366F1",
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=[r.record_date.strftime("%a %d") for r in recent],
                    y=[r.productivity_score / 20.0 for r in recent],
                    name="Productivity Index (x20%)",
                    mode="lines+markers",
                    line=dict(color="#22D3EE", width=2.5),
                )
            )
            apply_dark_plotly_layout(fig, height=260)
            st.plotly_chart(fig, use_container_width=True)
        else:
            render_empty_state("No Performance History Yet", "Complete study blocks to track daily trends.")

