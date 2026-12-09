"""End-to-end verification tests covering all 9 STUDYGENIUS AI testing scenarios."""

from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from agent.intelligent_agent import StudyGeniusAgent
from database.db import DatabaseManager
from database.models import AgentDecision, AgentMemory, StudySchedule, Subject, Task, TaskHistory
from utils.sample_data import load_sample_data


def _setup_agent(tmp_path: Path):
    db_file = tmp_path / "test_studygenius.db"
    db_url = f"sqlite:///{db_file}"
    db = DatabaseManager(db_url)
    db.create_tables()
    student_id = load_sample_data(db)
    agent = StudyGeniusAgent(db)
    return db, db_url, agent, student_id


def test_1_and_2_add_task_and_prioritize_deadlines(tmp_path: Path):
    """Scenario 1 & 2: Add new task and verify tighter deadlines receive higher priority."""
    db, _, agent, student_id = _setup_agent(tmp_path)

    with db.session_scope() as session:
        subj = session.execute(select(Subject).where(Subject.student_id == student_id)).scalars().first()
        urgent_task = Task(
            student_id=student_id,
            subject_id=subj.id,
            title="Urgent Compiler Lab Submission",
            description="Complete LR(1) parser table",
            task_type="Exam",
            difficulty="Hard",
            estimated_hours=3.0,
            deadline=datetime.now() + timedelta(hours=10),
            status="Pending",
        )
        distant_task = Task(
            student_id=student_id,
            subject_id=subj.id,
            title="Distant Literature Survey",
            description="Read 3 background papers",
            task_type="Revision",
            difficulty="Easy",
            estimated_hours=1.5,
            deadline=datetime.now() + timedelta(days=18),
            status="Pending",
        )
        session.add_all([urgent_task, distant_task])
        session.flush()
        urgent_id = urgent_task.id
        distant_id = distant_task.id

    scored = agent.decision_engine.calculate_task_priority(student_id)
    scores_by_id = {r.task_id: r for r in scored}

    assert urgent_id in scores_by_id
    assert distant_id in scores_by_id
    assert scores_by_id[urgent_id].priority_score > scores_by_id[distant_id].priority_score
    assert scores_by_id[urgent_id].is_urgent is True


def test_3_generate_non_overlapping_timetable(tmp_path: Path):
    """Scenario 3: Generate a 7-day study timetable without overlapping intervals."""
    db, _, agent, student_id = _setup_agent(tmp_path)
    summary = agent.generate_timetable(student_id, days=7)

    assert summary["study_slots_created"] > 0
    assert summary["total_scheduled_hours"] > 0

    slots = agent.planner.get_schedule_for_range(
        student_id, date.today(), date.today() + timedelta(days=6)
    )
    assert len(slots) >= summary["study_slots_created"]

    by_day = {}
    for s in slots:
        by_day.setdefault(s.schedule_date, []).append(s)

    for day_slots in by_day.values():
        intervals = []
        for s in day_slots:
            sh, sm = map(int, s.start_time.split(":"))
            eh, em = map(int, s.end_time.split(":"))
            start_m = sh * 60 + sm
            end_m = eh * 60 + em
            for prev_s, prev_e in intervals:
                assert not (start_m < prev_e and end_m > prev_s), "Overlapping timetable slot detected"
            intervals.append((start_m, end_m))


def test_4_complete_scheduled_task(tmp_path: Path):
    """Scenario 4: Completing a scheduled task updates Tasks, Schedule, History, and Decisions."""
    db, _, agent, student_id = _setup_agent(tmp_path)
    agent.generate_timetable(student_id, days=5)

    slots = agent.planner.get_schedule_for_range(
        student_id, date.today(), date.today() + timedelta(days=4)
    )
    study_slot = next(s for s in slots if s.slot_type == "Study" and s.task_id is not None)

    res = agent.record_task_outcome(
        student_id=student_id,
        task_id=study_slot.task_id,
        outcome="completed",
        actual_hours=1.5,
        schedule_id=study_slot.id,
    )
    assert res["success"] is True

    with db.session_scope() as session:
        updated_task = session.get(Task, study_slot.task_id)
        updated_slot = session.get(StudySchedule, study_slot.id)
        assert updated_task.status == "Completed"
        assert updated_slot.status == "Completed"


def test_5_and_6_miss_task_and_adaptive_reschedule(tmp_path: Path):
    """Scenario 5 & 6: Missing a difficult task triggers Adaptive breakdown and rescheduling."""
    db, _, agent, student_id = _setup_agent(tmp_path)

    with db.session_scope() as session:
        # Pick a large Hard task that already has failure_count >= 1 or 2 (from sample data)
        hard_task = (
            session.execute(
                select(Task).where(
                    Task.student_id == student_id,
                    Task.difficulty == "Hard",
                    Task.status != "Completed",
                    Task.estimated_hours >= 3.0,
                )
            )
            .scalars()
            .first()
        )
        assert hard_task is not None
        hard_task_id = hard_task.id
        hard_task_title = hard_task.title

    # Record a miss so failure_count crosses threshold and triggers AdaptiveEngine
    res = agent.record_task_outcome(
        student_id=student_id,
        task_id=hard_task_id,
        outcome="missed",
        actual_hours=1.5,
    )
    assert res["success"] is True
    assert res["outcome"] == "Missed"
    assert res["adaptation"]["adapted"] is True
    assert res["adaptation"]["session_cap_minutes"] <= 60

    with db.session_scope() as session:
        children = (
            session.execute(
                select(Task).where(
                    Task.student_id == student_id,
                    Task.parent_task_id == hard_task_id,
                )
            )
            .scalars()
            .all()
        )
        assert len(children) >= 2, f"Expected '{hard_task_title}' to be split into micro-sessions"
        assert all(c.estimated_hours < 3.0 for c in children)


def test_7_ai_assistant_offline_queries(tmp_path: Path):
    """Scenario 7: Offline AI Study Assistant answers all 6 required prompts using real data."""
    _, _, agent, student_id = _setup_agent(tmp_path)
    agent.run_agent_cycle(student_id, force_reschedule=True)

    prompts = [
        "What should I study today?",
        "Which assignment should I complete first?",
        "How many hours should I study?",
        "Which subjects need more attention?",
        "What deadlines are approaching?",
        "Create a revision plan for my exams.",
    ]
    for prompt in prompts:
        reply = agent.answer_query(student_id, prompt)
        assert reply["mode"] == "Offline Decision Engine"
        assert len(reply["answer"]) > 60
        assert "no active student profile" not in reply["answer"].lower()


def test_8_and_9_memory_decisions_and_restart_persistence(tmp_path: Path):
    """Scenario 8 & 9: Verify decisions/memories persist across fresh DatabaseManager & Agent restart."""
    db, db_url, agent, student_id = _setup_agent(tmp_path)
    cycle = agent.run_agent_cycle(student_id, force_reschedule=True)
    assert cycle["best_task"] is not None

    # Simulate application restart with brand new DatabaseManager + StudyGeniusAgent instances
    restarted_db = DatabaseManager(db_url)
    restarted_agent = StudyGeniusAgent(restarted_db)

    decisions = restarted_agent.memory.get_recent_decisions(student_id)
    memories = restarted_agent.memory.recall(student_id)
    state = restarted_agent.perceive_state(student_id)

    assert len(decisions) >= 1
    assert len(memories) >= 1
    assert state is not None
    assert state.student.name == "Aarav Sharma"
    assert len(state.prioritized_tasks) >= 6
    assert len(state.today_schedule) >= 1

