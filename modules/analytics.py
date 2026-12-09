"""Module 8: Interactive Academic Performance Analytics (Plotly)."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import select

from agent.intelligent_agent import StudyGeniusAgent
from database.db import DatabaseManager
from database.models import PerformanceRecord, TaskHistory
from modules.ui_components import apply_dark_plotly_layout, render_empty_state, render_metric_card


def render_analytics(
    db: DatabaseManager, agent: StudyGeniusAgent, student_id: int | None
) -> None:
    """Render interactive Plotly analytics for study hours, completion, subjects, and trends."""
    st.markdown("### Performance & Productivity Analytics")
    st.caption("Interactive visualizations derived from your persistent task history and daily study logs.")

    if student_id is None:
        render_empty_state("No Student Data", "Load sample data or create a profile to view analytics.")
        return

    progress = agent.decision_engine.analyse_student_progress(student_id)
    with db.session_scope() as session:
        perf_rows = list(
            session.execute(
                select(PerformanceRecord)
                .where(PerformanceRecord.student_id == student_id)
                .order_by(PerformanceRecord.record_date)
            ).scalars().all()
        )
        history_rows = list(
            session.execute(
                select(TaskHistory)
                .where(TaskHistory.student_id == student_id)
                .order_by(TaskHistory.recorded_at)
            ).scalars().all()
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card("Completion Rate", f"{progress['completion_pct']}%", f"{progress['completed_count']}/{progress['total_tasks']} tasks")
    with c2:
        render_metric_card("Weekly Study Hours", f"{progress['weekly_studied_hours']}h", f"Target: {progress['daily_study_hours'] * 7:.1f}h/wk")
    with c3:
        render_metric_card("Avg Productivity", f"{progress['avg_productivity']}%", "Last 7 recorded days")
    with c4:
        render_metric_card("Pending Workload", f"{progress['pending_hours']}h", f"{progress['pending_count']} active tasks")

    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        if perf_rows:
            pdf = pd.DataFrame(
                [
                    {
                        "Date": r.record_date.strftime("%b %d"),
                        "Planned Hours": r.planned_hours,
                        "Studied Hours": r.studied_hours,
                        "Productivity %": r.productivity_score,
                    }
                    for r in perf_rows[-14:]
                ]
            )
            fig_hours = go.Figure()
            fig_hours.add_trace(
                go.Bar(name="Planned Hours", x=pdf["Date"], y=pdf["Planned Hours"], marker_color="#334155")
            )
            fig_hours.add_trace(
                go.Bar(name="Studied Hours", x=pdf["Date"], y=pdf["Studied Hours"], marker_color="#6366F1")
            )
            fig_hours.update_layout(barmode="group")
            apply_dark_plotly_layout(fig_hours, height=330, title="Daily Study Hours: Planned vs. Actual")
            st.plotly_chart(fig_hours, use_container_width=True)
        else:
            render_empty_state("No Daily Logs", "Complete scheduled sessions to plot daily study hours.")

    with r1_c2:
        if progress["total_tasks"] > 0:
            fig_pie = go.Figure(
                data=[
                    go.Pie(
                        labels=["Completed Tasks", "Pending Tasks"],
                        values=[progress["completed_count"], progress["pending_count"]],
                        hole=0.52,
                        marker=dict(colors=["#10B981", "#6366F1"]),
                        textinfo="percent+value",
                        textposition="inside",
                    )
                ]
            )
            apply_dark_plotly_layout(fig_pie, height=330, title="Pending vs. Completed Tasks")
            st.plotly_chart(fig_pie, use_container_width=True)
        else:
            render_empty_state("No Tasks Tracked", "Add academic tasks to view completion breakdown.")

    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        subj_health = progress["subject_health"]
        if subj_health:
            sdf = pd.DataFrame(subj_health)
            fig_subj = go.Figure()
            fig_subj.add_trace(
                go.Bar(
                    x=sdf["subject"],
                    y=sdf["current_score"],
                    marker_color=sdf["color"].tolist(),
                    text=[f"{s:.0f}%" for s in sdf["current_score"]],
                    textposition="outside",
                    name="Current Score (%)",
                )
            )
            apply_dark_plotly_layout(fig_subj, height=340, title="Subject-Wise Academic Performance (%)")
            fig_subj.update_yaxes(range=[0, 110])
            st.plotly_chart(fig_subj, use_container_width=True)
        else:
            render_empty_state("No Subjects", "Add subjects in Student Profile to inspect subject scores.")

    with r2_c2:
        if perf_rows:
            tdf = pd.DataFrame(
                [
                    {
                        "Date": r.record_date.strftime("%b %d"),
                        "Productivity Score": r.productivity_score,
                        "Tasks Completed": r.tasks_completed,
                        "Tasks Missed": r.tasks_missed,
                    }
                    for r in perf_rows[-14:]
                ]
            )
            fig_trend = px.area(
                tdf,
                x="Date",
                y="Productivity Score",
                markers=True,
                color_discrete_sequence=["#22D3EE"],
            )
            apply_dark_plotly_layout(fig_trend, height=340, title="Weekly Productivity Trend (%)")
            fig_trend.update_yaxes(range=[0, 105])
            st.plotly_chart(fig_trend, use_container_width=True)

    # Task History Summary Table
    st.markdown("#### Recent Task Execution History")
    if history_rows:
        hdf = pd.DataFrame(
            [
                {
                    "Timestamp": h.recorded_at.strftime("%b %d, %I:%M %p"),
                    "Task": h.task_title,
                    "Subject": h.subject_name,
                    "Event": h.event_type,
                    "Difficulty": h.difficulty,
                    "Planned (h)": h.planned_hours,
                    "Actual (h)": h.actual_hours,
                    "Notes": h.outcome_notes,
                }
                for h in reversed(history_rows[-15:])
            ]
        )
        st.dataframe(hdf, use_container_width=True, hide_index=True)
    else:
        render_empty_state("No Task History", "Task creations, completions, misses, and adaptive splits appear here.")

