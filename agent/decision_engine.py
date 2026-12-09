"""Autonomous Decision Engine with Explicit Agent Tooling."""

import uuid
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import select

from agent.adaptive_engine import AdaptiveEngine
from agent.agent_memory import AgentMemoryManager
from agent.priority_engine import PriorityEngine, TaskPriorityResult
from agent.study_planner import StudyPlanner
from database.db import DatabaseManager
from database.models import PerformanceRecord, Student, StudySchedule, Subject, Task, TaskHistory


class DecisionEngine:
    """Selects tools autonomously based on academic state and explains every recommendation."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        memory_manager: AgentMemoryManager,
        priority_engine: PriorityEngine,
        planner: StudyPlanner,
        adaptive_engine: AdaptiveEngine,
    ) -> None:
        self.db = db_manager
        self.memory = memory_manager
        self.priority_engine = priority_engine
        self.planner = planner
        self.adaptive_engine = adaptive_engine

    # ------------------------------------------------------------------
    # Explicit Agent Toolset (Section 5)
    # ------------------------------------------------------------------
    def get_pending_tasks(self, student_id: int) -> List[Task]:
        """Tool: Retrieve all pending or in-progress tasks for the student."""
        with self.db.session_scope() as session:
            rows = list(
                session.execute(
                    select(Task)
                    .where(Task.student_id == student_id, Task.status != "Completed")
                    .order_by(Task.deadline)
                ).scalars().all()
            )
            for row in rows:
                if row.subject:
                    _ = row.subject.name
                    _ = row.subject.color_hex
            return rows

    def calculate_task_priority(self, student_id: int) -> List[TaskPriorityResult]:
        """Tool: Score and rank all pending tasks using hybrid ML + rule-based logic."""
        with self.db.session_scope() as session:
            student = session.get(Student, student_id)
            if student is None:
                return []
            subjects = {
                s.id: s
                for s in session.execute(select(Subject).where(Subject.student_id == student_id)).scalars().all()
            }
            tasks = list(
                session.execute(select(Task).where(Task.student_id == student_id)).scalars().all()
            )
            history = list(
                session.execute(
                    select(TaskHistory).where(TaskHistory.student_id == student_id)
                ).scalars().all()
            )

        self.priority_engine.calibrate_with_history(
            [{"event_type": h.event_type, "difficulty": h.difficulty} for h in history]
        )
        scored = self.priority_engine.score_tasks(student, subjects, tasks)

        with self.db.session_scope() as session:
            for item in scored:
                db_task = session.get(Task, item.task_id)
                if db_task:
                    db_task.priority_score = item.priority_score
                    db_task.priority_label = item.priority_label
        return scored

    def get_upcoming_deadlines(
        self, student_id: int, within_hours: int = 72
    ) -> List[TaskPriorityResult]:
        """Tool: Identify urgent tasks due within the specified horizon (or overdue)."""
        scored = self.calculate_task_priority(student_id)
        return [t for t in scored if t.hours_until_deadline <= within_hours]

    def generate_study_schedule(self, student_id: int, days: int = 7) -> Dict[str, Any]:
        """Tool: Build an optimized non-overlapping timetable for the student."""
        scored = self.calculate_task_priority(student_id)
        with self.db.session_scope() as session:
            student = session.get(Student, student_id)
        if student is None:
            return {"study_slots_created": 0, "total_scheduled_hours": 0.0}

        session_cap = self.memory.get_learned_session_cap(student_id)
        effective_hours = self.memory.get_effective_daily_hours(student_id, student.daily_study_hours)
        return self.planner.generate_schedule(
            student=student,
            prioritized_tasks=scored,
            days=days,
            max_session_minutes=session_cap,
            effective_daily_hours=effective_hours,
        )

    def reschedule_incomplete_tasks(self, student_id: int) -> Dict[str, Any]:
        """Tool: Trigger adaptive analysis and reschedule missed/incomplete sessions."""
        cycle_id = f"adapt-{uuid.uuid4().hex[:8]}"
        return self.adaptive_engine.adapt_and_reschedule(student_id, cycle_id=cycle_id)

    def analyse_student_progress(self, student_id: int) -> Dict[str, Any]:
        """Tool: Evaluate completion rate, workload, weak subjects, and productivity trend."""
        with self.db.session_scope() as session:
            student = session.get(Student, student_id)
            subjects = list(
                session.execute(select(Subject).where(Subject.student_id == student_id)).scalars().all()
            )
            tasks = list(
                session.execute(select(Task).where(Task.student_id == student_id)).scalars().all()
            )
            perf_rows = list(
                session.execute(
                    select(PerformanceRecord)
                    .where(PerformanceRecord.student_id == student_id)
                    .order_by(PerformanceRecord.record_date)
                ).scalars().all()
            )

        total_tasks = len(tasks)
        completed_tasks = [t for t in tasks if t.status == "Completed"]
        pending_tasks = [t for t in tasks if t.status != "Completed"]
        completion_pct = round((len(completed_tasks) / total_tasks) * 100.0, 1) if total_tasks else 0.0
        pending_hours = round(sum(max(0.25, t.estimated_hours - t.actual_hours) for t in pending_tasks), 2)

        subject_health = []
        for subj in subjects:
            subj_tasks = [t for t in tasks if t.subject_id == subj.id]
            subj_done = sum(1 for t in subj_tasks if t.status == "Completed")
            subj_pending = len(subj_tasks) - subj_done
            subj_misses = sum(t.failure_count for t in subj_tasks)
            attention_score = round(
                (100.0 - subj.current_score) * 0.6 + subj_pending * 8.0 + subj_misses * 10.0, 1
            )
            subject_health.append(
                {
                    "subject_id": subj.id,
                    "subject": subj.name,
                    "code": subj.code or "",
                    "current_score": subj.current_score,
                    "difficulty": subj.difficulty_level,
                    "importance": subj.importance_weight,
                    "pending_tasks": subj_pending,
                    "completed_tasks": subj_done,
                    "missed_attempts": subj_misses,
                    "attention_score": attention_score,
                    "color": subj.color_hex,
                }
            )
        subject_health.sort(key=lambda s: -s["attention_score"])

        weekly_hours = round(sum(r.studied_hours for r in perf_rows[-7:]), 2)
        avg_productivity = (
            round(sum(r.productivity_score for r in perf_rows[-7:]) / len(perf_rows[-7:]), 1)
            if perf_rows
            else 0.0
        )

        return {
            "student_name": student.name if student else "Student",
            "daily_study_hours": student.daily_study_hours if student else 4.0,
            "total_tasks": total_tasks,
            "completed_count": len(completed_tasks),
            "pending_count": len(pending_tasks),
            "completion_pct": completion_pct,
            "pending_hours": pending_hours,
            "weekly_studied_hours": weekly_hours,
            "avg_productivity": avg_productivity,
            "subject_health": subject_health,
            "subjects_needing_attention": [s for s in subject_health if s["attention_score"] >= 25.0][:3],
        }

    def save_agent_decision(
        self,
        student_id: int,
        cycle_id: str,
        tool_used: str,
        action_taken: str,
        reasoning: str,
        recommendation: str,
        selected_task: Optional[TaskPriorityResult] = None,
        schedule_changes: str = "",
        context_snapshot: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Tool: Persist an explainable decision entry in Agent_Decisions."""
        return self.memory.log_decision(
            student_id=student_id,
            cycle_id=cycle_id,
            tool_used=tool_used,
            action_taken=action_taken,
            reasoning=reasoning,
            recommendation=recommendation,
            selected_task_id=selected_task.task_id if selected_task else None,
            selected_task_title=selected_task.title if selected_task else None,
            priority_score=selected_task.priority_score if selected_task else None,
            schedule_changes=schedule_changes,
            context_snapshot=context_snapshot,
        )

    # ------------------------------------------------------------------
    # Autonomous Decision Selection Loop
    # ------------------------------------------------------------------
    def decide_and_act(self, student_id: int, force_reschedule: bool = False) -> Dict[str, Any]:
        """Observe academic state, choose tools autonomously, pick next task, and explain why."""
        cycle_id = f"cycle-{uuid.uuid4().hex[:8]}"
        tools_invoked: List[str] = []

        # Step 1: Check for missed sessions / adaptive needs
        adaptive_check = self.adaptive_engine.detect_missed_and_struggling_tasks(student_id)
        tools_invoked.append("analyse_student_progress()")
        progress = self.analyse_student_progress(student_id)

        adaptation_result = None
        if adaptive_check["overdue_scheduled_slots"]:
            tools_invoked.append("reschedule_incomplete_tasks()")
            adaptation_result = self.adaptive_engine.adapt_and_reschedule(student_id, cycle_id=cycle_id)

        # Step 2: Score tasks and inspect deadlines
        tools_invoked.append("calculate_task_priority()")
        prioritized = self.calculate_task_priority(student_id)

        tools_invoked.append("get_upcoming_deadlines()")
        urgent_tasks = [t for t in prioritized if t.is_urgent]

        # Step 3: Ensure today's & weekly schedule exists or refresh when requested
        today_slots = self.planner.get_schedule_for_range(student_id, date.today(), date.today())
        schedule_result = None
        if force_reschedule or (prioritized and not today_slots and adaptation_result is None):
            tools_invoked.append("generate_study_schedule()")
            schedule_result = self.generate_study_schedule(student_id, days=7)

        # Step 4: Select Best Next Task and craft concrete recommendation
        best_task = prioritized[0] if prioritized else None
        learned_cap = self.memory.get_learned_session_cap(student_id)

        if best_task:
            block_mins = min(learned_cap, max(30, int(round(best_task.remaining_hours * 60))))
            recommendation = (
                f"Focus immediately on '{best_task.title}' ({best_task.subject_name}) "
                f"for a {block_mins}-minute deep-work block. {best_task.explanation}"
            )
            reasoning = (
                f"Evaluated {len(prioritized)} pending task(s) across {len(progress['subject_health'])} subjects. "
                f"Identified {len(urgent_tasks)} urgent task(s). Selected '{best_task.title}' "
                f"with top priority score {best_task.priority_score:.1f}/100 ({best_task.priority_label}). "
                f"Rule score={best_task.rule_score:.1f}, ML score={best_task.ml_score:.1f}."
            )
            action_taken = f"Selected Next Task: {best_task.title}"
        else:
            recommendation = "All scheduled academic tasks are complete. Use today's time for light revision or adding new upcoming goals."
            reasoning = f"Evaluated {progress['total_tasks']} total tasks; 0 pending tasks remain."
            action_taken = "Verified Zero Pending Backlog"

        schedule_note = ""
        if adaptation_result:
            schedule_note = f"Auto-adapted schedule ({adaptation_result['missed_slots_marked']} missed slots handled)."
        elif schedule_result:
            schedule_note = f"Generated {schedule_result['study_slots_created']} study blocks ({schedule_result['total_scheduled_hours']}h)."

        tools_invoked.append("save_agent_decision()")
        self.save_agent_decision(
            student_id=student_id,
            cycle_id=cycle_id,
            tool_used=", ".join(tools_invoked),
            action_taken=action_taken,
            reasoning=reasoning,
            recommendation=recommendation,
            selected_task=best_task,
            schedule_changes=schedule_note,
            context_snapshot={
                "urgent_count": len(urgent_tasks),
                "pending_hours": progress["pending_hours"],
                "completion_pct": progress["completion_pct"],
                "learned_session_cap": learned_cap,
            },
        )

        return {
            "cycle_id": cycle_id,
            "tools_invoked": tools_invoked,
            "best_task": best_task,
            "prioritized_tasks": prioritized,
            "urgent_tasks": urgent_tasks,
            "progress": progress,
            "recommendation": recommendation,
            "reasoning": reasoning,
            "adaptation_result": adaptation_result,
            "schedule_result": schedule_result,
        }

