"""Module 3: Intelligent Task Manager with CRUD and Live AI Priority Scoring."""

from datetime import date, datetime, time, timedelta

import streamlit as st
from sqlalchemy import select

from agent.intelligent_agent import StudyGeniusAgent
from config import DIFFICULTY_LEVELS, TASK_TYPES
from database.db import DatabaseManager
from database.models import Subject, Task, TaskHistory
from modules.ui_components import priority_badge_html, render_empty_state
from utils.helpers import (
    format_countdown,
    format_hours,
    safe_escape,
    validate_deadline,
    validate_non_empty,
    validate_positive_float,
)


def render_task_manager(
    db: DatabaseManager, agent: StudyGeniusAgent, student_id: int
) -> None:
    """Render task creation, editing, deletion, completion, and AI priority ranking."""
    st.markdown("### Intelligent Task Manager")
    st.caption("Manage assignments, exams, revisions, and projects. Every change updates the AI priority queue.")

    with db.session_scope() as session:
        subjects = list(
            session.execute(
                select(Subject).where(Subject.student_id == student_id).order_by(Subject.name)
            ).scalars().all()
        )
        all_tasks = list(
            session.execute(
                select(Task).where(Task.student_id == student_id).order_by(Task.deadline)
            ).scalars().all()
        )
        for t in all_tasks:
            if t.subject:
                _ = t.subject.name

    if not subjects:
        render_empty_state(
            "Add Subjects First",
            "Before creating tasks, add at least one subject in Student Profile or load the sample data.",
        )
        return

    subj_by_name = {f"{s.name} ({s.code or 'Course'})": s for s in subjects}

    # Add Task Form
    with st.expander("Add New Academic Task", expanded=False):
        with st.form("add_task_form"):
            c1, c2 = st.columns([2, 1.3])
            with c1:
                task_title = st.text_input("Task Name *", placeholder="e.g., Neural Networks Backprop Lab")
            with c2:
                selected_subj_label = st.selectbox("Subject *", list(subj_by_name.keys()))

            task_desc = st.text_area(
                "Task Description",
                placeholder="Topics, deliverables, or exam chapters...",
                height=70,
            )

            c3, c4, c5, c6, c7 = st.columns(5)
            with c3:
                task_type = st.selectbox("Task Type", TASK_TYPES)
            with c4:
                difficulty = st.selectbox("Difficulty", DIFFICULTY_LEVELS, index=1)
            with c5:
                est_hours = st.number_input("Est. Hours *", min_value=0.5, max_value=40.0, value=2.5, step=0.5)
            with c6:
                dl_date = st.date_input("Deadline Date *", value=date.today() + timedelta(days=3))
            with c7:
                dl_time = st.time_input("Deadline Time", value=time(23, 59))

            submit_task = st.form_submit_button("Add Task & Re-Prioritize", type="primary")
            if submit_task:
                ok_t, clean_title = validate_non_empty(task_title, "Task name", min_len=3)
                ok_h, err_h = validate_positive_float(est_hours, "Estimated time", 0.5, 40.0)
                ok_d, deadline_dt, err_d = validate_deadline(dl_date, dl_time, allow_past=False)

                if not ok_t:
                    st.error(clean_title)
                elif not ok_h:
                    st.error(err_h)
                elif not ok_d or deadline_dt is None:
                    st.error(err_d)
                else:
                    chosen_subj = subj_by_name[selected_subj_label]
                    dup = any(
                        t.title.lower() == clean_title.lower()
                        and t.subject_id == chosen_subj.id
                        and t.status != "Completed"
                        for t in all_tasks
                    )
                    if dup:
                        st.warning("An active task with this exact name already exists for this subject.")
                    else:
                        with db.session_scope() as session:
                            new_task = Task(
                                student_id=student_id,
                                subject_id=chosen_subj.id,
                                title=clean_title,
                                description=task_desc.strip(),
                                task_type=task_type,
                                difficulty=difficulty,
                                estimated_hours=float(est_hours),
                                actual_hours=0.0,
                                deadline=deadline_dt,
                                status="Pending",
                            )
                            session.add(new_task)
                            session.flush()
                            session.add(
                                TaskHistory(
                                    student_id=student_id,
                                    task_id=new_task.id,
                                    task_title=new_task.title,
                                    subject_name=chosen_subj.name,
                                    event_type="Created",
                                    planned_hours=float(est_hours),
                                    actual_hours=0.0,
                                    difficulty=difficulty,
                                    outcome_notes="Task created via Intelligent Task Manager.",
                                )
                            )
                        agent.decision_engine.calculate_task_priority(student_id)
                        st.toast(f"Added '{clean_title}' and recalculated AI priorities.", icon="✅")
                        st.rerun()

    # Filters
    f1, f2, f3 = st.columns([1.2, 1.2, 1.6])
    with f1:
        status_filter = st.selectbox("Filter Status", ["Pending Only", "Completed Only", "All Tasks"])
    with f2:
        subject_filter = st.selectbox("Filter Subject", ["All Subjects"] + [s.name for s in subjects])
    with f3:
        search_q = st.text_input("Search Tasks", placeholder="Search title or description...")

    prioritized_map = {
        r.task_id: r for r in agent.decision_engine.calculate_task_priority(student_id)
    }

    filtered = []
    for t in all_tasks:
        if status_filter == "Pending Only" and t.status == "Completed":
            continue
        if status_filter == "Completed Only" and t.status != "Completed":
            continue
        subj_name = t.subject.name if t.subject else "General"
        if subject_filter != "All Subjects" and subj_name != subject_filter:
            continue
        if search_q.strip() and search_q.lower() not in t.title.lower() and search_q.lower() not in t.description.lower():
            continue
        filtered.append(t)

    # Sort pending tasks by priority descending
    filtered.sort(
        key=lambda t: (
            1 if t.status == "Completed" else 0,
            -(prioritized_map[t.id].priority_score if t.id in prioritized_map else t.priority_score),
            t.deadline,
        )
    )

    if not filtered:
        render_empty_state("No Matching Tasks", "Adjust filters above or add a new academic task.")
        return

    for task in filtered:
        subj_name = task.subject.name if task.subject else "General"
        p_res = prioritized_map.get(task.id)
        score = p_res.priority_score if p_res else task.priority_score
        label = p_res.priority_label if p_res else task.priority_label
        badge = priority_badge_html("Low" if task.status == "Completed" else label)

        st.markdown(
            f"""
            <div class="sg-card" style="margin-bottom:0.5rem;">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
                    <div>
                        <strong style="font-size:1.02rem;color:#F8FAFC;">{safe_escape(task.title)}</strong>
                        <span style="color:#94A3B8;font-size:0.85rem;"> &bull; {safe_escape(subj_name)} &bull; {safe_escape(task.task_type)}</span>
                    </div>
                    <div>{badge} &nbsp;<span style="font-size:0.84rem;color:#CBD5E1;">Score: <strong>{score:.1f}</strong></span></div>
                </div>
                <div style="font-size:0.86rem;color:#94A3B8;margin-top:0.35rem;">
                    {safe_escape(task.description or 'No description provided.')}
                </div>
                <div style="font-size:0.82rem;color:#CBD5E1;margin-top:0.45rem;">
                    Difficulty: <strong>{safe_escape(task.difficulty)}</strong> &bull;
                    Est: <strong>{format_hours(task.estimated_hours)}</strong> &bull;
                    Deadline: <strong>{safe_escape(task.deadline.strftime('%b %d, %Y %I:%M %p'))}</strong>
                    ({safe_escape('Done' if task.status == 'Completed' else format_countdown(task.deadline))}) &bull;
                    Status: <strong>{safe_escape(task.status)}</strong> &bull;
                    Misses: <strong>{task.failure_count}</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Action row per task
        a1, a2, a3, a4 = st.columns([1.1, 1.1, 1.1, 1.0])
        if task.status != "Completed":
            with a1:
                if st.button("Mark Completed", key=f"tm_done_{task.id}", use_container_width=True):
                    res = agent.record_task_outcome(student_id, task.id, "completed")
                    st.toast(res["message"], icon="✅")
                    st.rerun()
            with a2:
                if st.button("Log Missed", key=f"tm_miss_{task.id}", use_container_width=True):
                    res = agent.record_task_outcome(student_id, task.id, "missed")
                    st.toast(res["message"], icon="🔄")
                    st.rerun()
        else:
            with a1:
                if st.button("Reopen Task", key=f"tm_reopen_{task.id}", use_container_width=True):
                    with db.session_scope() as session:
                        db_t = session.get(Task, task.id)
                        if db_t:
                            db_t.status = "Pending"
                            db_t.completed_at = None
                    agent.decision_engine.calculate_task_priority(student_id)
                    st.toast(f"Reopened '{task.title}'.", icon="↩️")
                    st.rerun()
            with a2:
                st.write("")

        with a3:
            with st.popover("Edit Task", use_container_width=True):
                with st.form(f"edit_task_{task.id}"):
                    new_title = st.text_input("Title", value=task.title)
                    new_desc = st.text_area("Description", value=task.description, height=60)
                    new_diff = st.selectbox(
                        "Difficulty",
                        DIFFICULTY_LEVELS,
                        index=DIFFICULTY_LEVELS.index(task.difficulty) if task.difficulty in DIFFICULTY_LEVELS else 1,
                    )
                    new_est = st.number_input(
                        "Estimated Hours",
                        min_value=0.5,
                        max_value=40.0,
                        value=float(task.estimated_hours),
                        step=0.5,
                    )
                    new_dl_date = st.date_input("Deadline Date", value=task.deadline.date())
                    new_dl_time = st.time_input("Deadline Time", value=task.deadline.time())
                    if st.form_submit_button("Save Changes", type="primary"):
                        ok_nt, clean_nt = validate_non_empty(new_title, "Task title", 3)
                        ok_nh, err_nh = validate_positive_float(new_est, "Estimated hours", 0.5, 40.0)
                        ok_nd, new_dt, err_nd = validate_deadline(new_dl_date, new_dl_time, allow_past=True)
                        if not ok_nt:
                            st.error(clean_nt)
                        elif not ok_nh:
                            st.error(err_nh)
                        elif not ok_nd or new_dt is None:
                            st.error(err_nd)
                        else:
                            with db.session_scope() as session:
                                db_t = session.get(Task, task.id)
                                if db_t:
                                    db_t.title = clean_nt
                                    db_t.description = new_desc.strip()
                                    db_t.difficulty = new_diff
                                    db_t.estimated_hours = float(new_est)
                                    db_t.deadline = new_dt
                            agent.decision_engine.calculate_task_priority(student_id)
                            st.toast(f"Updated '{clean_nt}'.", icon="✅")
                            st.rerun()

        with a4:
            if st.button("Delete", key=f"tm_del_{task.id}", use_container_width=True):
                with db.session_scope() as session:
                    db_t = session.get(Task, task.id)
                    if db_t:
                        session.delete(db_t)
                agent.decision_engine.calculate_task_priority(student_id)
                st.toast(f"Deleted task '{task.title}'.", icon="🗑️")
                st.rerun()

