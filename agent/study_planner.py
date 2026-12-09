"""Automatic Daily & Weekly Study Timetable Generator."""

from datetime import date, datetime, time, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select

from config import (
    DEFAULT_BREAK_MINUTES,
    MAX_CONTINUOUS_STUDY_MINUTES,
    MIN_SESSION_MINUTES,
    PREFERRED_TIME_WINDOWS,
)
from database.db import DatabaseManager
from database.models import Student, StudySchedule
from agent.priority_engine import TaskPriorityResult


def _minutes_to_hhmm(total_minutes: int) -> str:
    """Convert minutes from midnight into HH:MM string."""
    total_minutes = total_minutes % (24 * 60)
    hours = total_minutes // 60
    mins = total_minutes % 60
    return f"{hours:02d}:{mins:02d}"


def _hhmm_to_minutes(hhmm: str) -> int:
    """Parse HH:MM string into minutes from midnight."""
    parts = hhmm.split(":")
    return int(parts[0]) * 60 + int(parts[1])


class StudyPlanner:
    """Allocates prioritized tasks into non-overlapping daily and weekly study schedules."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager

    def generate_schedule(
        self,
        student: Student,
        prioritized_tasks: List[TaskPriorityResult],
        days: int = 7,
        start_date: Optional[date] = None,
        max_session_minutes: Optional[int] = None,
        effective_daily_hours: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Generate an optimized non-overlapping timetable with breaks and deadline awareness."""
        plan_start = start_date or date.today()
        daily_hours = effective_daily_hours or float(student.daily_study_hours or 4.0)
        daily_capacity_mins = max(60, int(round(daily_hours * 60)))
        session_cap = max(MIN_SESSION_MINUTES, int(max_session_minutes or MAX_CONTINUOUS_STUDY_MINUTES))
        windows = PREFERRED_TIME_WINDOWS.get(
            student.preferred_study_time, PREFERRED_TIME_WINDOWS["Flexible"]
        )

        # Track remaining minutes to schedule for each prioritized task
        task_queue: List[Dict[str, Any]] = [
            {
                "task": item,
                "remaining_mins": max(MIN_SESSION_MINUTES, int(round(item.remaining_hours * 60))),
            }
            for item in prioritized_tasks
            if item.status != "Completed" and item.remaining_hours > 0
        ]

        # Preserve completed slots on the planning horizon; remove uncompleted future Scheduled slots
        end_horizon = plan_start + timedelta(days=days - 1)
        preserved_intervals: Dict[date, List[Tuple[int, int]]] = {}

        with self.db.session_scope() as session:
            existing_slots = session.execute(
                select(StudySchedule).where(
                    StudySchedule.student_id == student.id,
                    StudySchedule.schedule_date >= plan_start,
                    StudySchedule.schedule_date <= end_horizon,
                )
            ).scalars().all()

            for slot in existing_slots:
                if slot.status == "Completed":
                    s_min = _hhmm_to_minutes(slot.start_time)
                    e_min = _hhmm_to_minutes(slot.end_time)
                    preserved_intervals.setdefault(slot.schedule_date, []).append((s_min, e_min))
                else:
                    session.delete(slot)

        new_slots: List[StudySchedule] = []
        now_dt = datetime.now()

        for day_offset in range(days):
            current_day = plan_start + timedelta(days=day_offset)
            day_intervals = list(preserved_intervals.get(current_day, []))
            already_done_study_mins = sum(end - start for start, end in day_intervals)
            remaining_day_budget = max(0, daily_capacity_mins - already_done_study_mins)
            if remaining_day_budget < MIN_SESSION_MINUTES:
                continue

            # Build available candidate time blocks for current_day from student's preferred windows
            for win_start_hr, win_end_hr in windows:
                if remaining_day_budget < MIN_SESSION_MINUTES:
                    break
                cursor = win_start_hr * 60
                win_end = win_end_hr * 60

                # For today, do not schedule sessions in the past
                if current_day == date.today():
                    min_future = now_dt.hour * 60 + ((now_dt.minute // 15) + 1) * 15
                    if min_future > cursor:
                        cursor = min_future

                while cursor + MIN_SESSION_MINUTES <= win_end and remaining_day_budget >= MIN_SESSION_MINUTES:
                    # Select highest-priority eligible task (prefer tasks whose deadline hasn't passed or urgent backlog)
                    chosen_entry = self._pick_task_for_day(task_queue, current_day)
                    if chosen_entry is None:
                        break

                    task_res: TaskPriorityResult = chosen_entry["task"]
                    # Adaptive cap: Hard tasks or previously missed tasks use tighter session cap
                    task_cap = session_cap
                    if task_res.difficulty == "Hard" and task_res.failure_count > 0:
                        task_cap = min(task_cap, 60)

                    alloc_mins = min(
                        chosen_entry["remaining_mins"],
                        task_cap,
                        remaining_day_budget,
                        win_end - cursor,
                    )
                    # Snap to clean 15-minute increments while keeping >= MIN_SESSION_MINUTES
                    if alloc_mins >= MIN_SESSION_MINUTES:
                        alloc_mins = max(MIN_SESSION_MINUTES, (alloc_mins // 15) * 15)
                    else:
                        break

                    slot_start = cursor
                    slot_end = slot_start + alloc_mins

                    # Avoid overlapping with preserved completed intervals
                    if self._overlaps(slot_start, slot_end, day_intervals):
                        cursor += 15
                        continue

                    new_slots.append(
                        StudySchedule(
                            student_id=student.id,
                            task_id=task_res.task_id,
                            schedule_date=current_day,
                            start_time=_minutes_to_hhmm(slot_start),
                            end_time=_minutes_to_hhmm(slot_end),
                            duration_minutes=alloc_mins,
                            slot_type="Study",
                            status="Scheduled",
                            notes=f"{task_res.subject_name} | Priority {task_res.priority_score:.0f} ({task_res.priority_label})",
                        )
                    )
                    day_intervals.append((slot_start, slot_end))
                    chosen_entry["remaining_mins"] -= alloc_mins
                    remaining_day_budget -= alloc_mins
                    cursor = slot_end

                    # Insert a restorative break if more study follows in the same window
                    has_more_work = any(e["remaining_mins"] >= MIN_SESSION_MINUTES for e in task_queue)
                    if (
                        has_more_work
                        and remaining_day_budget >= MIN_SESSION_MINUTES
                        and cursor + DEFAULT_BREAK_MINUTES + MIN_SESSION_MINUTES <= win_end
                        and not self._overlaps(cursor, cursor + DEFAULT_BREAK_MINUTES, day_intervals)
                    ):
                        new_slots.append(
                            StudySchedule(
                                student_id=student.id,
                                task_id=None,
                                schedule_date=current_day,
                                start_time=_minutes_to_hhmm(cursor),
                                end_time=_minutes_to_hhmm(cursor + DEFAULT_BREAK_MINUTES),
                                duration_minutes=DEFAULT_BREAK_MINUTES,
                                slot_type="Break",
                                status="Scheduled",
                                notes="Cognitive recharge & active recall break",
                            )
                        )
                        day_intervals.append((cursor, cursor + DEFAULT_BREAK_MINUTES))
                        cursor += DEFAULT_BREAK_MINUTES

                if all(e["remaining_mins"] < MIN_SESSION_MINUTES for e in task_queue):
                    break

        with self.db.session_scope() as session:
            for slot in new_slots:
                session.add(slot)

        unscheduled = [
            {
                "task_id": e["task"].task_id,
                "title": e["task"].title,
                "unscheduled_hours": round(e["remaining_mins"] / 60.0, 2),
                "deadline": e["task"].deadline,
            }
            for e in task_queue
            if e["remaining_mins"] >= MIN_SESSION_MINUTES
        ]

        study_slots_count = sum(1 for s in new_slots if s.slot_type == "Study")
        total_scheduled_hours = round(
            sum(s.duration_minutes for s in new_slots if s.slot_type == "Study") / 60.0, 2
        )

        return {
            "days_planned": days,
            "study_slots_created": study_slots_count,
            "break_slots_created": len(new_slots) - study_slots_count,
            "total_scheduled_hours": total_scheduled_hours,
            "session_cap_minutes": session_cap,
            "daily_hours_budget": daily_hours,
            "unscheduled_overflow": unscheduled,
        }

    @staticmethod
    def _pick_task_for_day(
        task_queue: List[Dict[str, Any]], current_day: date
    ) -> Optional[Dict[str, Any]]:
        """Select highest-priority task that still needs scheduled minutes."""
        eligible = [e for e in task_queue if e["remaining_mins"] >= MIN_SESSION_MINUTES]
        if not eligible:
            return None
        # Prefer tasks whose deadline is on or soon after current_day while respecting priority order
        due_soon = [
            e for e in eligible if e["task"].deadline.date() >= current_day and (e["task"].deadline.date() - current_day).days <= 2
        ]
        if due_soon:
            return due_soon[0]
        return eligible[0]

    @staticmethod
    def _overlaps(start: int, end: int, intervals: List[Tuple[int, int]]) -> bool:
        """Return True if [start, end) overlaps any existing interval."""
        return any(start < existing_end and end > existing_start for existing_start, existing_end in intervals)

    def get_schedule_for_range(
        self, student_id: int, start_date: date, end_date: date
    ) -> List[StudySchedule]:
        """Retrieve StudySchedule rows between start_date and end_date ordered chronologically."""
        with self.db.session_scope() as session:
            stmt = (
                select(StudySchedule)
                .where(
                    StudySchedule.student_id == student_id,
                    StudySchedule.schedule_date >= start_date,
                    StudySchedule.schedule_date <= end_date,
                )
                .order_by(StudySchedule.schedule_date, StudySchedule.start_time)
            )
            rows = list(session.execute(stmt).scalars().all())
            # Eagerly access task and subject titles before session closes
            for row in rows:
                if row.task:
                    _ = row.task.title
                    _ = row.task.difficulty
                    _ = row.task.priority_label
                    if row.task.subject:
                        _ = row.task.subject.name
                        _ = row.task.subject.color_hex
            return rows

