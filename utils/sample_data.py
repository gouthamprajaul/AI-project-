"""Realistic academic sample data seeding and reset utilities."""

from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select

from config import SUBJECT_COLORS
from database.db import DatabaseManager
from database.models import (
    AgentDecision,
    AgentMemory,
    PerformanceRecord,
    Student,
    StudySchedule,
    Subject,
    Task,
    TaskHistory,
)


def clear_all_data(db_manager: DatabaseManager, student_id: Optional[int] = None) -> None:
    """Remove all records for a student (or reset the entire database)."""
    with db_manager.session_scope() as session:
        if student_id is not None:
            student = session.get(Student, student_id)
            if student is not None:
                session.delete(student)
        else:
            for model in (
                AgentDecision,
                AgentMemory,
                PerformanceRecord,
                StudySchedule,
                TaskHistory,
                Task,
                Subject,
                Student,
            ):
                session.query(model).delete()


def load_sample_data(db_manager: DatabaseManager, force_reset: bool = False) -> int:
    """Seed realistic student profile, 5 subjects, 10 tasks, history, and performance logs."""
    with db_manager.session_scope() as session:
        existing = session.execute(select(Student)).scalars().first()
        if existing is not None and not force_reset:
            return existing.id

    if force_reset:
        clear_all_data(db_manager)

    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    today = date.today()

    with db_manager.session_scope() as session:
        student = Student(
            name="Aarav Sharma",
            email="aarav.sharma@university.edu",
            academic_goal="Achieve 9.2+ CGPA and complete Semester 6 AI & Systems projects on time",
            target_gpa=9.2,
            daily_study_hours=4.5,
            preferred_study_time="Evening (17:00-22:00)",
            learning_pace="Balanced",
        )
        session.add(student)
        session.flush()

        subjects_seed = [
            ("Artificial Intelligence", "CS401", "Hard", 5, "A+", 71.0, SUBJECT_COLORS[0]),
            ("Operating Systems", "CS304", "Hard", 4, "A", 67.5, SUBJECT_COLORS[1]),
            ("Database Management Systems", "CS302", "Medium", 4, "A+", 82.0, SUBJECT_COLORS[2]),
            ("Computer Networks", "CS306", "Medium", 3, "A", 85.0, SUBJECT_COLORS[3]),
            ("Linear Algebra & Probability", "MA204", "Medium", 4, "A", 75.5, SUBJECT_COLORS[4]),
        ]

        subject_map = {}
        for name, code, diff, weight, target_grade, score, color in subjects_seed:
            subj = Subject(
                student_id=student.id,
                name=name,
                code=code,
                difficulty_level=diff,
                importance_weight=weight,
                target_grade=target_grade,
                current_score=score,
                color_hex=color,
            )
            session.add(subj)
            session.flush()
            subject_map[name] = subj

        # 10 realistic academic tasks across all 5 subjects (8 pending/missed, 2 completed)
        tasks_seed = [
            {
                "subject": "Artificial Intelligence",
                "title": "A* Search & Heuristic Lab Report",
                "description": "Implement admissible heuristics for 8-puzzle and analyze node expansion.",
                "task_type": "Assignment",
                "difficulty": "Hard",
                "estimated_hours": 3.5,
                "actual_hours": 0.0,
                "deadline": now + timedelta(days=1, hours=18),
                "status": "Pending",
                "failure_count": 1,
            },
            {
                "subject": "Operating Systems",
                "title": "Deadlock & Banker's Algorithm Exam Prep",
                "description": "Solve numerical problems on resource allocation graphs and page replacement.",
                "task_type": "Exam",
                "difficulty": "Hard",
                "estimated_hours": 4.5,
                "actual_hours": 0.0,
                "deadline": now + timedelta(days=2, hours=10),
                "status": "Pending",
                "failure_count": 2,
            },
            {
                "subject": "Database Management Systems",
                "title": "B+ Tree Indexing & Normalization Sheet",
                "description": "Complete BCNF decomposition exercises and query execution plan comparison.",
                "task_type": "Assignment",
                "difficulty": "Medium",
                "estimated_hours": 2.0,
                "actual_hours": 0.0,
                "deadline": now + timedelta(days=3, hours=20),
                "status": "Pending",
                "failure_count": 0,
            },
            {
                "subject": "Linear Algebra & Probability",
                "title": "Eigenvalues & Markov Chains Midterm Revision",
                "description": "Review diagonalization, steady-state vectors, and Bayes theorem problems.",
                "task_type": "Exam",
                "difficulty": "Medium",
                "estimated_hours": 3.0,
                "actual_hours": 0.0,
                "deadline": now + timedelta(days=4, hours=9),
                "status": "Pending",
                "failure_count": 0,
            },
            {
                "subject": "Artificial Intelligence",
                "title": "Bayesian Network Mini-Project",
                "description": "Build probabilistic inference module and evaluate accuracy on benchmark cases.",
                "task_type": "Project",
                "difficulty": "Hard",
                "estimated_hours": 5.0,
                "actual_hours": 0.5,
                "deadline": now + timedelta(days=6, hours=23),
                "status": "Pending",
                "failure_count": 2,
            },
            {
                "subject": "Computer Networks",
                "title": "TCP Congestion Control Packet Trace",
                "description": "Analyze Wireshark capture for slow start, AIMD, and fast retransmit.",
                "task_type": "Assignment",
                "difficulty": "Easy",
                "estimated_hours": 1.5,
                "actual_hours": 0.0,
                "deadline": now + timedelta(days=5, hours=17),
                "status": "Pending",
                "failure_count": 0,
            },
            {
                "subject": "Operating Systems",
                "title": "Virtual Memory & Thrashing Summary Notes",
                "description": "Condense TLB, multi-level paging, and working-set concepts for quick review.",
                "task_type": "Revision",
                "difficulty": "Medium",
                "estimated_hours": 1.5,
                "actual_hours": 0.0,
                "deadline": now + timedelta(days=7, hours=21),
                "status": "Pending",
                "failure_count": 0,
            },
            {
                "subject": "Database Management Systems",
                "title": "ACID Transactions & Locking Quiz Prep",
                "description": "Revise strict 2PL, deadlock prevention timestamps, and isolation levels.",
                "task_type": "Revision",
                "difficulty": "Easy",
                "estimated_hours": 1.0,
                "actual_hours": 0.0,
                "deadline": now + timedelta(days=8, hours=19),
                "status": "Pending",
                "failure_count": 0,
            },
            {
                "subject": "Computer Networks",
                "title": "Subnetting & CIDR Routing Worksheet",
                "description": "Completed VLSM address allocation table for 5 enterprise subnets.",
                "task_type": "Assignment",
                "difficulty": "Easy",
                "estimated_hours": 1.5,
                "actual_hours": 1.5,
                "deadline": now - timedelta(days=1),
                "status": "Completed",
                "failure_count": 0,
            },
            {
                "subject": "Linear Algebra & Probability",
                "title": "SVD & PCA Practice Problem Set",
                "description": "Completed singular value decomposition derivations and dimensionality proofs.",
                "task_type": "Revision",
                "difficulty": "Medium",
                "estimated_hours": 2.0,
                "actual_hours": 2.25,
                "deadline": now - timedelta(days=2),
                "status": "Completed",
                "failure_count": 0,
            },
        ]

        created_tasks = []
        for item in tasks_seed:
            subj = subject_map[item["subject"]]
            is_done = item["status"] == "Completed"
            task = Task(
                student_id=student.id,
                subject_id=subj.id,
                title=item["title"],
                description=item["description"],
                task_type=item["task_type"],
                difficulty=item["difficulty"],
                estimated_hours=item["estimated_hours"],
                actual_hours=item["actual_hours"],
                deadline=item["deadline"],
                status=item["status"],
                priority_score=0.0 if is_done else 60.0,
                priority_label="Low" if is_done else "Medium",
                failure_count=item["failure_count"],
                completed_at=(now - timedelta(days=1)) if is_done else None,
            )
            session.add(task)
            session.flush()
            created_tasks.append((task, subj.name))

        # Historical task events so adaptive learning & analytics have authentic history
        history_seed = [
            (
                created_tasks[8][0].id,
                created_tasks[8][0].title,
                "Computer Networks",
                "Completed",
                1.5,
                1.5,
                "Easy",
                "Completed on schedule during evening study block.",
                now - timedelta(days=1, hours=2),
            ),
            (
                created_tasks[9][0].id,
                created_tasks[9][0].title,
                "Linear Algebra & Probability",
                "Completed",
                2.0,
                2.25,
                "Medium",
                "Completed with slightly higher study time than estimated.",
                now - timedelta(days=2, hours=3),
            ),
            (
                created_tasks[1][0].id,
                created_tasks[1][0].title,
                "Operating Systems",
                "Missed",
                2.5,
                0.0,
                "Hard",
                "Missed planned 2.5h continuous Hard session; fatigued after evening classes.",
                now - timedelta(days=2, hours=1),
            ),
            (
                created_tasks[1][0].id,
                created_tasks[1][0].title,
                "Operating Systems",
                "Missed",
                2.0,
                0.0,
                "Hard",
                "Second missed Hard OS session; candidate for chunked scheduling.",
                now - timedelta(days=1, hours=4),
            ),
            (
                created_tasks[4][0].id,
                created_tasks[4][0].title,
                "Artificial Intelligence",
                "Missed",
                3.0,
                0.5,
                "Hard",
                "Started 3h block but stopped early; needs smaller 1h milestones.",
                now - timedelta(days=3, hours=1),
            ),
            (
                created_tasks[4][0].id,
                created_tasks[4][0].title,
                "Artificial Intelligence",
                "Missed",
                2.5,
                0.0,
                "Hard",
                "Postponed long project block due to competing assignment deadlines.",
                now - timedelta(days=1, hours=1),
            ),
        ]
        for tid, title, sname, ev, ph, ah, diff, notes, rec_at in history_seed:
            session.add(
                TaskHistory(
                    student_id=student.id,
                    task_id=tid,
                    task_title=title,
                    subject_name=sname,
                    event_type=ev,
                    planned_hours=ph,
                    actual_hours=ah,
                    difficulty=diff,
                    outcome_notes=notes,
                    recorded_at=rec_at,
                )
            )

        # Past 7 days performance records
        perf_seed = [
            (today - timedelta(days=6), 4.0, 3.5, 1, 0, 84.0, 4, "Consistent morning revision"),
            (today - timedelta(days=5), 4.5, 4.0, 1, 0, 86.0, 4, "Strong focus on DBMS"),
            (today - timedelta(days=4), 4.5, 2.5, 0, 1, 58.0, 3, "Missed part of OS problem set"),
            (today - timedelta(days=3), 4.5, 3.0, 1, 1, 67.0, 3, "AI project block too long"),
            (today - timedelta(days=2), 4.5, 3.75, 1, 1, 74.0, 4, "Completed SVD & PCA set"),
            (today - timedelta(days=1), 4.5, 3.25, 1, 1, 71.0, 3, "Subnetting done; OS deferred"),
            (today, 4.5, 1.5, 0, 0, 78.0, 4, "Active study day in progress"),
        ]
        for rdate, ph, sh, tc, tm, pscore, focus, notes in perf_seed:
            session.add(
                PerformanceRecord(
                    student_id=student.id,
                    subject_id=None,
                    record_date=rdate,
                    planned_hours=ph,
                    studied_hours=sh,
                    tasks_completed=tc,
                    tasks_missed=tm,
                    productivity_score=pscore,
                    focus_rating=focus,
                    notes=notes,
                )
            )

        # Initial Agent Memory entry
        session.add(
            AgentMemory(
                student_id=student.id,
                memory_type="Pattern",
                memory_key="hard_task_session_cap",
                memory_value='{"recommended_max_session_minutes": 60, "reason": "Repeated misses on >2h Hard blocks"}',
                confidence=0.82,
                observation_count=2,
            )
        )

        return student.id

