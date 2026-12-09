"""Adaptive AI Agent Engine for detecting missed tasks, splitting overload, and re-planning."""

from datetime import date, datetime, timedelta
from typing import Any, Dict, List

from sqlalchemy import select

from agent.agent_memory import AgentMemoryManager
from agent.priority_engine import PriorityEngine
from agent.study_planner import StudyPlanner
from config import ADAPTIVE_FAILURE_THRESHOLD, MAX_CONTINUOUS_STUDY_MINUTES
from database.db import DatabaseManager
from database.models import Student, StudySchedule, Subject, Task, TaskHistory


class AdaptiveEngine:
    """Monitors task failures/missed sessions, adapts study plans, and learns student limits."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        memory_manager: AgentMemoryManager,
        priority_engine: PriorityEngine,
        planner: StudyPlanner,
    ) -> None:
        self.db = db_manager
        self.memory = memory_manager
        self.priority_engine = priority_engine
        self.planner = planner

    def detect_missed_and_struggling_tasks(self, student_id: int) -> Dict[str, Any]:
        """Scan past scheduled slots and task failure history to find incomplete/struggling work."""
        now = datetime.now()
        today = date.today()
        overdue_slot_ids: List[int] = []
        struggling_tasks: List[Dict[str, Any]] = []

        with self.db.session_scope() as session:
            # 1. Detect scheduled study slots from past dates (or earlier today) still marked Scheduled
            slots = session.execute(
                select(StudySchedule).where(
                    StudySchedule.student_id == student_id,
                    StudySchedule.slot_type == "Study",
                    StudySchedule.status == "Scheduled",
                    StudySchedule.schedule_date <= today,
                )
            ).scalars().all()

            for slot in slots:
                slot_end_dt = datetime.combine(
                    slot.schedule_date,
                    datetime.strptime(slot.end_time, "%H:%M").time(),
                )
                if slot_end_dt < now:
                    overdue_slot_ids.append(slot.id)

            # 2. Detect tasks with repeated failures or Hard tasks taking multiple attempts
            tasks = session.execute(
                select(Task).where(
                    Task.student_id == student_id,
                    Task.status != "Completed",
                )
            ).scalars().all()

            for task in tasks:
                if task.failure_count >= ADAPTIVE_FAILURE_THRESHOLD or task.status == "Missed":
                    struggling_tasks.append(
                        {
                            "task_id": task.id,
                            "title": task.title,
                            "difficulty": task.difficulty,
                            "failure_count": task.failure_count,
                            "remaining_hours": max(0.25, task.estimated_hours - task.actual_hours),
                            "is_split_subtask": task.is_split_subtask,
                        }
                    )

        return {
            "overdue_scheduled_slots": overdue_slot_ids,
            "struggling_tasks": struggling_tasks,
            "needs_adaptation": bool(overdue_slot_ids or struggling_tasks),
        }

    def adapt_and_reschedule(self, student_id: int, cycle_id: str) -> Dict[str, Any]:
        """Analyze missed/hard tasks, split large struggling tasks, adjust session caps, and reschedule."""
        detection = self.detect_missed_and_struggling_tasks(student_id)
        actions_taken: List[str] = []
        split_tasks_created: List[str] = []
        missed_slots_marked = 0

        with self.db.session_scope() as session:
            student = session.get(Student, student_id)
            if student is None:
                return {"adapted": False, "message": "Student not found."}

            # Mark overdue Scheduled slots as Missed and increment task failure_count
            for slot_id in detection["overdue_scheduled_slots"]:
                slot = session.get(StudySchedule, slot_id)
                if slot and slot.status == "Scheduled":
                    slot.status = "Missed"
                    missed_slots_marked += 1
                    if slot.task_id:
                        task = session.get(Task, slot.task_id)
                        if task and task.status != "Completed":
                            task.failure_count += 1
                            subj_name = task.subject.name if task.subject else "General"
                            session.add(
                                TaskHistory(
                                    student_id=student_id,
                                    task_id=task.id,
                                    task_title=task.title,
                                    subject_name=subj_name,
                                    event_type="Missed",
                                    planned_hours=round(slot.duration_minutes / 60.0, 2),
                                    actual_hours=0.0,
                                    difficulty=task.difficulty,
                                    outcome_notes=f"Auto-detected missed scheduled slot on {slot.schedule_date} ({slot.start_time}-{slot.end_time}).",
                                )
                            )

            # Re-fetch pending tasks for splitting analysis
            pending_tasks = session.execute(
                select(Task).where(Task.student_id == student_id, Task.status != "Completed")
            ).scalars().all()

            hard_failures = sum(
                t.failure_count for t in pending_tasks if t.difficulty == "Hard"
            )

            # Break oversized struggling tasks into smaller focused milestones
            for task in pending_tasks:
                remaining = max(0.25, task.estimated_hours - task.actual_hours)
                already_has_children = (
                    session.execute(
                        select(Task).where(
                            Task.student_id == student_id,
                            Task.parent_task_id == task.id,
                        )
                    )
                    .scalars()
                    .first()
                    is not None
                )
                if (
                    task.failure_count >= ADAPTIVE_FAILURE_THRESHOLD
                    and remaining >= 2.5
                    and not task.is_split_subtask
                    and not already_has_children
                ):
                    chunks = 3 if remaining >= 4.0 else 2
                    chunk_hours = round(remaining / chunks, 2)
                    phase_labels = [
                        "Part 1: Core Concepts & Outline",
                        "Part 2: Guided Problem Solving",
                        "Part 3: Review & Final Polish",
                    ]
                    subj_name = task.subject.name if task.subject else "General"

                    for i in range(chunks):
                        # Stagger internal sub-deadlines slightly ahead of parent deadline
                        hours_offset = (chunks - 1 - i) * 6
                        sub_deadline = max(
                            datetime.now() + timedelta(hours=12 + i * 12),
                            task.deadline - timedelta(hours=hours_offset),
                        )
                        subtask = Task(
                            student_id=student_id,
                            subject_id=task.subject_id,
                            title=f"{task.title} [{phase_labels[i]}]",
                            description=f"Adaptive micro-session {i + 1}/{chunks} broken down from '{task.title}'. {task.description}",
                            task_type=task.task_type,
                            difficulty="Medium" if task.difficulty == "Hard" else task.difficulty,
                            estimated_hours=chunk_hours,
                            actual_hours=0.0,
                            deadline=sub_deadline,
                            status="Pending",
                            is_split_subtask=True,
                            parent_task_id=task.id,
                            failure_count=0,
                        )
                        session.add(subtask)
                        split_tasks_created.append(subtask.title)

                    # Mark parent container task as Completed/Replaced or convert its remaining work
                    task.status = "Completed"
                    task.completed_at = datetime.now()
                    task.description = (
                        f"[Split into {chunks} adaptive sub-sessions by StudyGenius AI] {task.description}"
                    )
                    session.add(
                        TaskHistory(
                            student_id=student_id,
                            task_id=task.id,
                            task_title=task.title,
                            subject_name=subj_name,
                            event_type="Split",
                            planned_hours=remaining,
                            actual_hours=task.actual_hours,
                            difficulty=task.difficulty,
                            outcome_notes=f"Split into {chunks} x {chunk_hours}h sub-tasks after {task.failure_count} missed attempts.",
                        )
                    )
                    actions_taken.append(
                        f"Decomposed '{task.title}' ({remaining:.1f}h, {task.difficulty}) into {chunks} smaller {chunk_hours:.1f}h sessions"
                    )

        # Update adaptive memory if Hard failures or missed slots were observed
        new_cap = MAX_CONTINUOUS_STUDY_MINUTES
        capacity_factor = 1.0
        if missed_slots_marked > 0 or hard_failures >= ADAPTIVE_FAILURE_THRESHOLD:
            new_cap = 45 if hard_failures >= 4 else 60
            capacity_factor = 0.85 if hard_failures >= 3 else 0.92
            self.memory.remember(
                student_id=student_id,
                memory_type="Adaptation",
                memory_key="hard_task_session_cap",
                value={
                    "recommended_max_session_minutes": new_cap,
                    "reason": f"Detected {hard_failures} cumulative Hard-task misses; shortened continuous blocks to {new_cap} mins.",
                },
                confidence=0.88,
            )
            self.memory.remember(
                student_id=student_id,
                memory_type="Adaptation",
                memory_key="daily_capacity_adjustment",
                value={
                    "capacity_factor": capacity_factor,
                    "reason": "Reduced unrealistic continuous workload allocation to improve completion consistency.",
                },
                confidence=0.84,
            )
            actions_taken.append(
                f"Reduced max continuous study block from 90 mins to {new_cap} mins and calibrated daily load to {int(capacity_factor * 100)}%"
            )

        # Re-prioritize and regenerate remaining timetable
        with self.db.session_scope() as session:
            student = session.get(Student, student_id)
            subjects = {
                s.id: s
                for s in session.execute(select(Subject).where(Subject.student_id == student_id)).scalars().all()
            }
            all_tasks = list(
                session.execute(select(Task).where(Task.student_id == student_id)).scalars().all()
            )

        history_dicts = [
            {"event_type": h.event_type, "difficulty": h.difficulty}
            for h in self._get_task_history(student_id)
        ]
        self.priority_engine.calibrate_with_history(history_dicts)
        prioritized = self.priority_engine.score_tasks(student, subjects, all_tasks)

        # Save updated priority scores
        with self.db.session_scope() as session:
            for res in prioritized:
                t = session.get(Task, res.task_id)
                if t:
                    t.priority_score = res.priority_score
                    t.priority_label = res.priority_label

        effective_hours = self.memory.get_effective_daily_hours(student_id, student.daily_study_hours)
        learned_cap = self.memory.get_learned_session_cap(student_id, new_cap)
        schedule_summary = self.planner.generate_schedule(
            student=student,
            prioritized_tasks=prioritized,
            days=7,
            max_session_minutes=learned_cap,
            effective_daily_hours=effective_hours,
        )

        if not actions_taken:
            actions_taken.append("Recalculated remaining study timetable based on latest priorities and completion progress")

        explanation = (
            "Adaptive feedback cycle complete: "
            + "; ".join(actions_taken)
            + f". Generated {schedule_summary['study_slots_created']} study sessions ({schedule_summary['total_scheduled_hours']}h) across 7 days."
        )

        self.memory.log_decision(
            student_id=student_id,
            cycle_id=cycle_id,
            tool_used="reschedule_incomplete_tasks()",
            action_taken="Adaptive Task Breakdown & Timetable Recalculation",
            selected_task_id=prioritized[0].task_id if prioritized else None,
            selected_task_title=prioritized[0].title if prioritized else None,
            priority_score=prioritized[0].priority_score if prioritized else None,
            reasoning=explanation,
            recommendation=(
                f"Start with '{prioritized[0].title}' in a focused {min(learned_cap, 60)}-minute block."
                if prioritized
                else "All pending tasks are completed."
            ),
            schedule_changes=f"Marked {missed_slots_marked} missed slot(s); created {len(split_tasks_created)} micro-task(s); scheduled {schedule_summary['study_slots_created']} slots.",
            context_snapshot={
                "missed_slots_marked": missed_slots_marked,
                "split_tasks_created": split_tasks_created,
                "session_cap_minutes": learned_cap,
                "effective_daily_hours": effective_hours,
            },
        )

        return {
            "adapted": True,
            "missed_slots_marked": missed_slots_marked,
            "split_tasks_created": split_tasks_created,
            "actions_taken": actions_taken,
            "session_cap_minutes": learned_cap,
            "effective_daily_hours": effective_hours,
            "schedule_summary": schedule_summary,
            "explanation": explanation,
        }

    def _get_task_history(self, student_id: int) -> List[TaskHistory]:
        with self.db.session_scope() as session:
            return list(
                session.execute(
                    select(TaskHistory).where(TaskHistory.student_id == student_id)
                ).scalars().all()
            )

