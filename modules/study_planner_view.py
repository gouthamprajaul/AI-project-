"""Modules 4, 5 & 6: AI Decision-Making Engine, Intelligent Study Planner & Adaptive Agent."""

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from agent.intelligent_agent import StudyGeniusAgent
from database.db import DatabaseManager
from modules.ui_components import apply_dark_plotly_layout, priority_badge_html, render_empty_state
from utils.helpers import format_countdown, format_hours, safe_escape


def render_study_planner(
    db: DatabaseManager, agent: StudyGeniusAgent, student_id: int
) -> None:
    """Render AI Decision Engine, Study Timetable, and Adaptive Feedback controls."""
    st.markdown("### AI Decision Engine & Adaptive Study Planner")
    st.caption(
        "Inspect how the agent computes priority scores, generates non-overlapping schedules, "
        "and adapts when tasks are missed."
    )

    state = agent.perceive_state(student_id)
    if state is None:
        render_empty_state("No Active Profile", "Configure a student profile first.")
        return

    tab_decision, tab_timetable, tab_adaptive = st.tabs(
        ["AI Priority & Decision Engine", "Daily & Weekly Timetable", "Adaptive AI Feedback"]
    )

    # ------------------------------------------------------------------
    # Tab 1: Module 4 — AI Decision-Making Engine
    # ------------------------------------------------------------------
    with tab_decision:
        c_act1, c_act2 = st.columns([2.5, 1])
        with c_act1:
            st.markdown("#### Hybrid Priority Matrix (Rule-Based + Scikit-learn RandomForest)")
        with c_act2:
            if st.button("Run Autonomous Decision Cycle", type="primary", use_container_width=True):
                res = agent.run_agent_cycle(student_id, force_reschedule=True)
                st.session_state["last_decision_cycle"] = res
                st.toast("Decision cycle executed and saved to Agent Activity Log.", icon="✅")
                st.rerun()

        prioritized = state.prioritized_tasks
        if not prioritized:
            render_empty_state("No Pending Tasks", "Add tasks in Task Manager to inspect priority scoring.")
        else:
            best = prioritized[0]
            st.markdown(
                f"""
                <div class="sg-hero">
                    <div class="sg-hero-eyebrow">Selected Best Next Task</div>
                    <div class="sg-hero-title">{safe_escape(best.title)} &mdash; {best.priority_score:.1f}/100 {priority_badge_html(best.priority_label)}</div>
                    <p class="sg-hero-body">
                        <strong>Causal Explanation:</strong> {safe_escape(best.explanation)}<br/>
                        <strong>Model Breakdown:</strong> Deterministic Rule Score = <strong>{best.rule_score:.1f}</strong> |
                        Scikit-learn ML Score = <strong>{best.ml_score:.1f}</strong> |
                        Urgent Flag = <strong>{'Yes' if best.is_urgent else 'No'}</strong>
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Factor breakdown bar chart for top 6 tasks
            top_slice = prioritized[:6]
            fig = go.Figure()
            factors = [
                ("Urgency", "urgency_score", "#EF4444"),
                ("Difficulty", "difficulty_score", "#F59E0B"),
                ("Subject Importance", "importance_score", "#6366F1"),
                ("Performance Gap", "performance_gap_score", "#22D3EE"),
                ("Workload Pressure", "workload_score", "#10B981"),
            ]
            titles = [t.title[:26] + ("..." if len(t.title) > 26 else "") for t in top_slice]
            for label, key, color in factors:
                fig.add_trace(
                    go.Bar(
                        name=label,
                        x=titles,
                        y=[t.factor_breakdown.get(key, 0.0) for t in top_slice],
                        marker_color=color,
                    )
                )
            fig.update_layout(barmode="group")
            apply_dark_plotly_layout(fig, height=340, title="Multi-Factor Priority Component Scores (0-100)")
            st.plotly_chart(fig, use_container_width=True)

            # Full Priority Table
            df = pd.DataFrame(
                [
                    {
                        "Rank": idx,
                        "Task": t.title,
                        "Subject": t.subject_name,
                        "Type": t.task_type,
                        "Difficulty": t.difficulty,
                        "Remaining": format_hours(t.remaining_hours),
                        "Deadline": format_countdown(t.deadline),
                        "Rule Score": t.rule_score,
                        "ML Score": t.ml_score,
                        "Final Priority": t.priority_score,
                        "Tier": t.priority_label,
                    }
                    for idx, t in enumerate(prioritized, 1)
                ]
            )
            st.dataframe(df, use_container_width=True, hide_index=True)

    # ------------------------------------------------------------------
    # Tab 2: Module 5 — Intelligent Study Planner
    # ------------------------------------------------------------------
    with tab_timetable:
        p1, p2, p3 = st.columns([1.4, 1, 1])
        with p1:
            horizon = st.selectbox("Planning Horizon", [3, 5, 7], index=2, format_func=lambda d: f"Next {d} Days")
        with p2:
            view_mode = st.selectbox("View Mode", ["Weekly Overview", "Today Only"])
        with p3:
            st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            if st.button("Generate / Refresh Timetable", type="primary", use_container_width=True):
                summary = agent.generate_timetable(student_id, days=horizon)
                st.session_state["last_schedule_summary"] = summary
                st.toast(
                    f"Scheduled {summary['study_slots_created']} study sessions ({summary['total_scheduled_hours']}h).",
                    icon="📅",
                )
                st.rerun()

        last_sum = st.session_state.get("last_schedule_summary")
        if last_sum and last_sum.get("unscheduled_overflow"):
            overflow_titles = ", ".join(o["title"] for o in last_sum["unscheduled_overflow"])
            st.warning(
                f"Capacity notice: Your current {last_sum['daily_hours_budget']}h/day budget left overflow hours for: {overflow_titles}. "
                "Consider increasing daily study hours or extending the horizon."
            )

        start_d = date.today()
        end_d = start_d if view_mode == "Today Only" else start_d + timedelta(days=horizon - 1)
        slots = agent.planner.get_schedule_for_range(student_id, start_d, end_d)

        if not slots:
            render_empty_state(
                "No Schedule Slots Found",
                "Click 'Generate / Refresh Timetable' to allocate your pending tasks into non-overlapping time blocks.",
            )
        else:
            # Visual Gantt-style timeline for Study slots
            study_only = [s for s in slots if s.slot_type == "Study"]
            if study_only:
                timeline_rows = []
                for s in study_only:
                    s_dt = f"{s.schedule_date} {s.start_time}:00"
                    e_dt = f"{s.schedule_date} {s.end_time}:00"
                    timeline_rows.append(
                        {
                            "Task": s.task.title if s.task else "Study Block",
                            "Start": s_dt,
                            "End": e_dt,
                            "Subject": s.task.subject.name if s.task and s.task.subject else "General",
                            "Status": s.status,
                        }
                    )
                tdf = pd.DataFrame(timeline_rows)
                fig_tl = px.timeline(
                    tdf,
                    x_start="Start",
                    x_end="End",
                    y="Subject",
                    color="Status",
                    hover_name="Task",
                    color_discrete_map={
                        "Scheduled": "#6366F1",
                        "Completed": "#10B981",
                        "Missed": "#EF4444",
                    },
                )
                fig_tl.update_yaxes(autorange="reversed")
                apply_dark_plotly_layout(fig_tl, height=300, title="Study Timeline Allocation")
                st.plotly_chart(fig_tl, use_container_width=True)

            # Day-by-day interactive schedule cards
            grouped: dict[date, list] = {}
            for s in slots:
                grouped.setdefault(s.schedule_date, []).append(s)

            for day_key in sorted(grouped.keys()):
                st.markdown(f"#### {day_key.strftime('%A, %b %d, %Y')}")
                for slot in grouped[day_key]:
                    is_break = slot.slot_type == "Break"
                    title = "Restorative Break" if is_break else (slot.task.title if slot.task else "Study Block")
                    subj = "" if is_break else (slot.task.subject.name if slot.task and slot.task.subject else "General")
                    css = "sg-slot-row sg-slot-break" if is_break else "sg-slot-row"

                    st.markdown(
                        f"""
                        <div class="{css}">
                            <div>
                                <strong style="color:#F8FAFC;">{safe_escape(slot.start_time)} - {safe_escape(slot.end_time)}</strong>
                                &nbsp;&bull;&nbsp; {safe_escape(title)}
                                <div style="font-size:0.82rem;color:#94A3B8;">
                                    {safe_escape(subj + ' | ' if subj else '')}{slot.duration_minutes} mins &bull; Status: <strong>{safe_escape(slot.status)}</strong>
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    if not is_break and slot.task_id and slot.status == "Scheduled":
                        b1, b2, _ = st.columns([1, 1, 3])
                        with b1:
                            if st.button("Mark Done", key=f"plan_done_{slot.id}", use_container_width=True):
                                res = agent.record_task_outcome(
                                    student_id=student_id,
                                    task_id=slot.task_id,
                                    outcome="completed",
                                    actual_hours=round(slot.duration_minutes / 60.0, 2),
                                    schedule_id=slot.id,
                                )
                                st.toast(res["message"], icon="✅")
                                st.rerun()
                        with b2:
                            if st.button("Mark Missed", key=f"plan_miss_{slot.id}", use_container_width=True):
                                res = agent.record_task_outcome(
                                    student_id=student_id,
                                    task_id=slot.task_id,
                                    outcome="missed",
                                    actual_hours=round(slot.duration_minutes / 60.0, 2),
                                    schedule_id=slot.id,
                                )
                                st.toast(res["message"], icon="🔄")
                                st.rerun()

    # ------------------------------------------------------------------
    # Tab 3: Module 6 — Adaptive AI Agent
    # ------------------------------------------------------------------
    with tab_adaptive:
        st.markdown("#### Adaptive Feedback & Behavioral Learning")
        detection = agent.adaptive_engine.detect_missed_and_struggling_tasks(student_id)

        m1, m2, m3 = st.columns(3)
        with m1:
            st.metric("Learned Session Cap", f"{state.learned_session_cap} mins", delta="Baseline: 90 mins")
        with m2:
            st.metric(
                "Effective Daily Load",
                f"{state.effective_daily_hours:.1f} hrs/day",
                delta=f"Profile: {state.student.daily_study_hours:.1f} hrs",
            )
        with m3:
            st.metric(
                "Struggling / High-Miss Tasks",
                str(len(detection["struggling_tasks"])),
                delta=f"{len(detection['overdue_scheduled_slots'])} overdue slot(s)",
            )

        if detection["struggling_tasks"]:
            st.info(
                f"Detected {len(detection['struggling_tasks'])} task(s) with repeated missed attempts. "
                "Triggering Adaptive Optimization will decompose large struggling tasks into smaller micro-sessions, "
                "cap continuous blocks, and recalculate your timetable."
            )
            for st_item in detection["struggling_tasks"]:
                st.markdown(
                    f"- **{safe_escape(st_item['title'])}** ({st_item['difficulty']}, "
                    f"{st_item['remaining_hours']:.1f}h remaining, {st_item['failure_count']} miss(es))"
                )
        else:
            st.success("No repeatedly missed tasks detected right now. Your workload pacing is healthy.")

        if st.button("Trigger Adaptive Optimization & Reschedule", type="primary"):
            adapt_res = agent.decision_engine.reschedule_incomplete_tasks(student_id)
            st.session_state["last_adapt_result"] = adapt_res
            st.toast("Adaptive AI Agent optimized tasks and timetable.", icon="🤖")
            st.rerun()

        last_adapt = st.session_state.get("last_adapt_result")
        if last_adapt:
            st.markdown(
                f"""
                <div class="sg-card">
                    <strong style="color:#22D3EE;">Latest Adaptive Action Report</strong>
                    <p style="margin:0.4rem 0 0 0;color:#E2E8F0;">{safe_escape(last_adapt['explanation'])}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("##### Stored Long-Term Agent Memories")
        if not state.memories:
            render_empty_state("No Behavioral Memories Recorded", "Memories accumulate as you complete or miss scheduled blocks.")
        else:
            for mem in state.memories:
                st.markdown(
                    f"""
                    <div class="sg-card" style="padding:0.8rem 1rem;">
                        <strong style="color:#818CF8;">{safe_escape(mem['memory_key'])}</strong>
                        <span style="color:#94A3B8;font-size:0.82rem;"> &bull; {safe_escape(mem['memory_type'])} &bull; Confidence {mem['confidence']:.0%} &bull; Observations: {mem['observation_count']}</span>
                        <div style="font-size:0.86rem;color:#CBD5E1;margin-top:0.25rem;">
                            {safe_escape(mem['value'].get('reason', str(mem['value'])))}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

