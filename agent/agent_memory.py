"""Persistent memory and decision-logging layer for STUDYGENIUS AI."""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, select

from database.db import DatabaseManager
from database.models import AgentDecision, AgentMemory, Task, TaskHistory


class AgentMemoryManager:
    """Manages long-term learned student patterns and explainable decision history."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager

    def remember(
        self,
        student_id: int,
        memory_type: str,
        memory_key: str,
        value: Dict[str, Any],
        confidence: float = 0.8,
    ) -> None:
        """Store or reinforce an observed behavioral pattern in Agent_Memory."""
        serialized = json.dumps(value)
        clamped_conf = max(0.1, min(0.99, float(confidence)))
        with self.db.session_scope() as session:
            existing = session.execute(
                select(AgentMemory).where(
                    AgentMemory.student_id == student_id,
                    AgentMemory.memory_key == memory_key,
                )
            ).scalar_one_or_none()
            if existing:
                existing.memory_type = memory_type
                existing.memory_value = serialized
                existing.confidence = round((existing.confidence + clamped_conf) / 2.0, 3)
                existing.observation_count += 1
                existing.last_updated = datetime.now()
            else:
                session.add(
                    AgentMemory(
                        student_id=student_id,
                        memory_type=memory_type,
                        memory_key=memory_key,
                        memory_value=serialized,
                        confidence=clamped_conf,
                        observation_count=1,
                    )
                )

    def recall(
        self,
        student_id: int,
        memory_key: Optional[str] = None,
        memory_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve stored memories for a student."""
        with self.db.session_scope() as session:
            stmt = select(AgentMemory).where(AgentMemory.student_id == student_id)
            if memory_key:
                stmt = stmt.where(AgentMemory.memory_key == memory_key)
            if memory_type:
                stmt = stmt.where(AgentMemory.memory_type == memory_type)
            stmt = stmt.order_by(desc(AgentMemory.last_updated))
            rows = session.execute(stmt).scalars().all()
            results = []
            for row in rows:
                try:
                    parsed = json.loads(row.memory_value)
                except json.JSONDecodeError:
                    parsed = {"raw": row.memory_value}
                results.append(
                    {
                        "id": row.id,
                        "memory_type": row.memory_type,
                        "memory_key": row.memory_key,
                        "value": parsed,
                        "confidence": row.confidence,
                        "observation_count": row.observation_count,
                        "last_updated": row.last_updated,
                    }
                )
            return results

    def get_learned_session_cap(self, student_id: int, default_minutes: int = 90) -> int:
        """Return the adaptive max continuous study block duration in minutes."""
        memories = self.recall(student_id, memory_key="hard_task_session_cap")
        if memories:
            cap = memories[0]["value"].get("recommended_max_session_minutes")
            if isinstance(cap, (int, float)) and 30 <= cap <= 120:
                return int(cap)
        return default_minutes

    def get_effective_daily_hours(self, student_id: int, nominal_hours: float) -> float:
        """Return adaptive daily study capacity if over-commitment was detected."""
        memories = self.recall(student_id, memory_key="daily_capacity_adjustment")
        if memories:
            factor = memories[0]["value"].get("capacity_factor", 1.0)
            if isinstance(factor, (int, float)) and 0.6 <= factor <= 1.15:
                return round(max(1.0, nominal_hours * float(factor)), 2)
        return float(nominal_hours)

    def get_subject_completion_stats(self, student_id: int) -> Dict[str, Dict[str, Any]]:
        """Summarize historical completion, misses, and time accuracy per subject."""
        with self.db.session_scope() as session:
            history_rows = session.execute(
                select(TaskHistory).where(TaskHistory.student_id == student_id)
            ).scalars().all()
            tasks = session.execute(
                select(Task).where(Task.student_id == student_id)
            ).scalars().all()

        stats: Dict[str, Dict[str, Any]] = {}
        for row in history_rows:
            entry = stats.setdefault(
                row.subject_name,
                {
                    "completed_events": 0,
                    "missed_events": 0,
                    "planned_hours_sum": 0.0,
                    "actual_hours_sum": 0.0,
                    "pending_count": 0,
                },
            )
            if row.event_type == "Completed":
                entry["completed_events"] += 1
                entry["planned_hours_sum"] += row.planned_hours
                entry["actual_hours_sum"] += row.actual_hours
            elif row.event_type == "Missed":
                entry["missed_events"] += 1

        for task in tasks:
            if task.status != "Completed":
                subj_name = task.subject.name if task.subject else "General"
                entry = stats.setdefault(
                    subj_name,
                    {
                        "completed_events": 0,
                        "missed_events": 0,
                        "planned_hours_sum": 0.0,
                        "actual_hours_sum": 0.0,
                        "pending_count": 0,
                    },
                )
                entry["pending_count"] += 1

        for entry in stats.values():
            total_attempts = entry["completed_events"] + entry["missed_events"]
            entry["completion_rate"] = (
                round(entry["completed_events"] / total_attempts, 2) if total_attempts > 0 else 0.75
            )
            entry["time_overrun_ratio"] = (
                round(entry["actual_hours_sum"] / entry["planned_hours_sum"], 2)
                if entry["planned_hours_sum"] > 0
                else 1.0
            )
        return stats

    def log_decision(
        self,
        student_id: int,
        cycle_id: str,
        tool_used: str,
        action_taken: str,
        reasoning: str,
        recommendation: str,
        selected_task_id: Optional[int] = None,
        selected_task_title: Optional[str] = None,
        priority_score: Optional[float] = None,
        schedule_changes: str = "",
        context_snapshot: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Persist an explainable agent decision record in Agent_Decisions."""
        with self.db.session_scope() as session:
            decision = AgentDecision(
                student_id=student_id,
                cycle_id=cycle_id,
                tool_used=tool_used,
                action_taken=action_taken,
                selected_task_id=selected_task_id,
                selected_task_title=selected_task_title,
                priority_score=priority_score,
                reasoning=reasoning,
                recommendation=recommendation,
                schedule_changes=schedule_changes,
                context_snapshot=json.dumps(context_snapshot or {}, default=str),
            )
            session.add(decision)
            session.flush()
            return decision.id

    def get_recent_decisions(self, student_id: int, limit: int = 50) -> List[AgentDecision]:
        """Fetch recent agent decisions ordered newest first."""
        with self.db.session_scope() as session:
            stmt = (
                select(AgentDecision)
                .where(AgentDecision.student_id == student_id)
                .order_by(desc(AgentDecision.created_at), desc(AgentDecision.id))
                .limit(limit)
            )
            return list(session.execute(stmt).scalars().all())

