"""Module 2: Student Profile, Subject Management, and Sample Data Controls."""

import streamlit as st
from sqlalchemy import select

from config import DIFFICULTY_LEVELS, SUBJECT_COLORS, TIME_PREFERENCES
from database.db import DatabaseManager
from database.models import Student, Subject
from modules.ui_components import render_empty_state
from utils.helpers import safe_escape, validate_non_empty, validate_positive_float
from utils.sample_data import clear_all_data, load_sample_data


def render_profile(db: DatabaseManager, student_id: int | None) -> None:
    """Render student profile editor, subject CRUD, and sample dataset reset controls."""
    st.markdown("### Student Academic Profile & Subjects")
    st.caption("Configure your study hours, preferred focus windows, academic goals, and tracked subjects.")

    student = None
    if student_id is not None:
        with db.session_scope() as session:
            student = session.get(Student, student_id)

    # Data Management Bar
    with st.expander("Sample Dataset & Reset Controls", expanded=(student is None)):
        st.write(
            "You can load the built-in realistic college dataset (5 subjects, 10 tasks, 7 days of metrics) "
            "or clear all sample data to enter your own academic workload."
        )
        col_load, col_clear = st.columns(2)
        with col_load:
            if st.button("Load / Reset Sample Data", type="primary", use_container_width=True):
                new_id = load_sample_data(db, force_reset=True)
                st.session_state["student_id"] = new_id
                st.toast("Loaded realistic sample dataset (5 subjects, 10 tasks).", icon="✅")
                st.rerun()
        with col_clear:
            if st.button("Clear All Data (Start Fresh)", use_container_width=True):
                clear_all_data(db)
                st.session_state["student_id"] = None
                st.toast("Cleared all stored student & sample data.", icon="🗑️")
                st.rerun()

    # Profile Create / Update Form
    st.markdown("#### 1. Student Information & Preferences")
    with st.form("student_profile_form"):
        c1, c2 = st.columns(2)
        with c1:
            name = st.text_input("Full Name *", value=student.name if student else "")
            email = st.text_input("Academic Email", value=(student.email or "") if student else "")
            target_gpa = st.number_input(
                "Target GPA / CGPA",
                min_value=1.0,
                max_value=10.0,
                step=0.1,
                value=float(student.target_gpa) if student else 9.0,
            )
        with c2:
            daily_hours = st.number_input(
                "Daily Available Study Hours *",
                min_value=0.5,
                max_value=16.0,
                step=0.5,
                value=float(student.daily_study_hours) if student else 4.0,
            )
            current_pref = student.preferred_study_time if student else TIME_PREFERENCES[2]
            pref_idx = TIME_PREFERENCES.index(current_pref) if current_pref in TIME_PREFERENCES else 2
            preferred_time = st.selectbox("Preferred Study Time", TIME_PREFERENCES, index=pref_idx)
            pace_options = ["Steady", "Balanced", "Intensive"]
            cur_pace = student.learning_pace if student and student.learning_pace in pace_options else "Balanced"
            learning_pace = st.selectbox("Learning Pace", pace_options, index=pace_options.index(cur_pace))

        academic_goal = st.text_area(
            "Academic Goals *",
            value=student.academic_goal if student else "Maintain strong GPA and complete all coursework ahead of deadlines.",
            height=80,
        )

        submitted = st.form_submit_button("Save Student Profile", type="primary")
        if submitted:
            ok_name, name_clean = validate_non_empty(name, "Student name")
            ok_goal, goal_clean = validate_non_empty(academic_goal, "Academic goal", min_len=4)
            ok_hrs, hrs_err = validate_positive_float(daily_hours, "Daily study hours", 0.5, 16.0)
            if not ok_name:
                st.error(name_clean)
            elif not ok_goal:
                st.error(goal_clean)
            elif not ok_hrs:
                st.error(hrs_err)
            else:
                with db.session_scope() as session:
                    if student is None:
                        new_student = Student(
                            name=name_clean,
                            email=email.strip() or None,
                            academic_goal=goal_clean,
                            target_gpa=float(target_gpa),
                            daily_study_hours=float(daily_hours),
                            preferred_study_time=preferred_time,
                            learning_pace=learning_pace,
                        )
                        session.add(new_student)
                        session.flush()
                        st.session_state["student_id"] = new_student.id
                    else:
                        db_student = session.get(Student, student.id)
                        db_student.name = name_clean
                        db_student.email = email.strip() or None
                        db_student.academic_goal = goal_clean
                        db_student.target_gpa = float(target_gpa)
                        db_student.daily_study_hours = float(daily_hours)
                        db_student.preferred_study_time = preferred_time
                        db_student.learning_pace = learning_pace
                st.toast("Student profile saved to SQLite.", icon="✅")
                st.rerun()

    if st.session_state.get("student_id") is None:
        return

    active_id = st.session_state["student_id"]

    # Subject Management
    st.markdown("#### 2. Academic Subjects")
    with db.session_scope() as session:
        subjects = list(
            session.execute(
                select(Subject).where(Subject.student_id == active_id).order_by(Subject.name)
            ).scalars().all()
        )

    with st.form("add_subject_form"):
        st.markdown("**Add New Subject**")
        s1, s2, s3 = st.columns([2, 1, 1])
        with s1:
            subj_name = st.text_input("Subject Name *", placeholder="e.g., Machine Learning")
        with s2:
            subj_code = st.text_input("Course Code", placeholder="e.g., CS405")
        with s3:
            subj_diff = st.selectbox("Difficulty Level", DIFFICULTY_LEVELS, index=1)

        s4, s5, s6 = st.columns(3)
        with s4:
            subj_weight = st.slider("Subject Importance (1-5)", min_value=1, max_value=5, value=4)
        with s5:
            subj_score = st.number_input("Current Score (%)", min_value=0.0, max_value=100.0, value=78.0, step=1.0)
        with s6:
            target_grade = st.text_input("Target Grade", value="A")

        add_subj_btn = st.form_submit_button("Add Subject")
        if add_subj_btn:
            ok_s, clean_s = validate_non_empty(subj_name, "Subject name")
            if not ok_s:
                st.error(clean_s)
            else:
                duplicate = any(s.name.lower() == clean_s.lower() for s in subjects)
                if duplicate:
                    st.warning(f"Subject '{clean_s}' already exists in your profile.")
                else:
                    color = SUBJECT_COLORS[len(subjects) % len(SUBJECT_COLORS)]
                    with db.session_scope() as session:
                        session.add(
                            Subject(
                                student_id=active_id,
                                name=clean_s,
                                code=subj_code.strip().upper() or None,
                                difficulty_level=subj_diff,
                                importance_weight=int(subj_weight),
                                target_grade=target_grade.strip() or "A",
                                current_score=float(subj_score),
                                color_hex=color,
                            )
                        )
                    st.toast(f"Added subject '{clean_s}'.", icon="✅")
                    st.rerun()

    if not subjects:
        render_empty_state(
            "No Subjects Added Yet",
            "Add your academic subjects above so you can attach assignments and exams to them.",
        )
    else:
        for subj in subjects:
            with st.container():
                c_info, c_edit, c_del = st.columns([3.2, 1.3, 0.8])
                with c_info:
                    st.markdown(
                        f"""
                        <div class="sg-card" style="padding:0.8rem 1rem;margin-bottom:0.5rem;">
                            <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:{safe_escape(subj.color_hex)};margin-right:8px;"></span>
                            <strong style="color:#F8FAFC;">{safe_escape(subj.name)}</strong>
                            <span style="color:#94A3B8;font-size:0.85rem;"> ({safe_escape(subj.code or 'N/A')})</span>
                            <div style="font-size:0.84rem;color:#CBD5E1;margin-top:0.25rem;">
                                Difficulty: <strong>{safe_escape(subj.difficulty_level)}</strong> &bull;
                                Importance: <strong>{subj.importance_weight}/5</strong> &bull;
                                Current Score: <strong>{subj.current_score:.1f}%</strong> &bull;
                                Target: <strong>{safe_escape(subj.target_grade)}</strong>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with c_edit:
                    new_score = st.number_input(
                        "Score %",
                        min_value=0.0,
                        max_value=100.0,
                        value=float(subj.current_score),
                        step=1.0,
                        key=f"score_input_{subj.id}",
                        label_visibility="collapsed",
                    )
                    if st.button("Update Score", key=f"upd_subj_{subj.id}", use_container_width=True):
                        with db.session_scope() as session:
                            db_s = session.get(Subject, subj.id)
                            if db_s:
                                db_s.current_score = float(new_score)
                        st.toast(f"Updated score for {subj.name}.", icon="✅")
                        st.rerun()
                with c_del:
                    if st.button("Delete", key=f"del_subj_{subj.id}", use_container_width=True):
                        with db.session_scope() as session:
                            db_s = session.get(Subject, subj.id)
                            if db_s:
                                session.delete(db_s)
                        st.toast(f"Deleted subject {subj.name}.", icon="🗑️")
                        st.rerun()

