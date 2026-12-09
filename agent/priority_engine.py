"""Hybrid ML + Rule-Based Task Priority Scoring Engine."""

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from config import DIFFICULTY_WEIGHTS, PRIORITY_FACTOR_WEIGHTS, TASK_TYPE_WEIGHTS
from database.models import Student, Subject, Task
from utils.helpers import format_countdown, priority_label_from_score


@dataclass
class TaskPriorityResult:
    """Structured priority evaluation for a single academic task."""

    task_id: int
    title: str
    subject_id: int
    subject_name: str
    subject_color: str
    task_type: str
    difficulty: str
    estimated_hours: float
    remaining_hours: float
    deadline: datetime
    hours_until_deadline: float
    status: str
    failure_count: int
    priority_score: float
    rule_score: float
    ml_score: float
    priority_label: str
    is_urgent: bool
    factor_breakdown: Dict[str, float] = field(default_factory=dict)
    explanation: str = ""


class PriorityEngine:
    """Computes explainable task priorities using domain rules + Scikit-learn regression."""

    FEATURE_COLUMNS = [
        "urgency_score",
        "difficulty_score",
        "time_pressure_score",
        "importance_score",
        "workload_score",
        "performance_gap_score",
        "type_score",
        "failure_risk_score",
    ]

    def __init__(self) -> None:
        self._model = self._build_and_train_base_model()

    def _build_and_train_base_model(self) -> RandomForestRegressor:
        """Train a deterministic Scikit-learn RandomForestRegressor on academic priority priors."""
        rng = np.random.default_rng(42)
        n_samples = 360
        urgency = rng.uniform(5, 100, n_samples)
        difficulty = rng.choice([35.0, 65.0, 95.0], size=n_samples)
        time_pressure = rng.uniform(10, 100, n_samples)
        importance = rng.uniform(20, 100, n_samples)
        workload = rng.uniform(10, 100, n_samples)
        perf_gap = rng.uniform(5, 65, n_samples)
        task_type = rng.choice([55.0, 70.0, 80.0, 95.0], size=n_samples)
        failure_risk = rng.choice([0.0, 30.0, 60.0, 90.0], size=n_samples, p=[0.55, 0.25, 0.15, 0.05])

        X = np.column_stack(
            [urgency, difficulty, time_pressure, importance, workload, perf_gap, task_type, failure_risk]
        )

        # Grounded synthetic target capturing non-linear interactions (e.g. urgent + hard + exam)
        interaction_boost = np.where((urgency > 70) & (difficulty >= 65), 7.5, 0.0)
        exam_boost = np.where((task_type >= 90) & (urgency > 50), 5.0, 0.0)
        y = (
            0.34 * urgency
            + 0.15 * difficulty
            + 0.11 * time_pressure
            + 0.14 * importance
            + 0.09 * workload
            + 0.11 * perf_gap
            + 0.06 * task_type
            + 0.06 * failure_risk
            + interaction_boost
            + exam_boost
        )
        y = np.clip(y, 5.0, 100.0)

        model = RandomForestRegressor(n_estimators=50, max_depth=8, random_state=42)
        model.fit(X, y)
        return model

    def calibrate_with_history(self, history_records: List[Dict[str, Any]]) -> None:
        """Adapt the ML model slightly when student history shows repeated misses on hard/urgent work."""
        if not history_records:
            return
        # Re-train with augmented student-specific historical samples if misses exist
        missed_hard = sum(
            1 for h in history_records if h.get("event_type") == "Missed" and h.get("difficulty") == "Hard"
        )
        if missed_hard == 0:
            return

        rng = np.random.default_rng(42)
        n_base = 320
        urgency = rng.uniform(5, 100, n_base)
        difficulty = rng.choice([35.0, 65.0, 95.0], size=n_base)
        time_pressure = rng.uniform(10, 100, n_base)
        importance = rng.uniform(20, 100, n_base)
        workload = rng.uniform(10, 100, n_base)
        perf_gap = rng.uniform(5, 65, n_base)
        task_type = rng.choice([55.0, 70.0, 80.0, 95.0], size=n_base)
        failure_risk = rng.choice([0.0, 30.0, 60.0, 90.0], size=n_base)

        X_base = np.column_stack(
            [urgency, difficulty, time_pressure, importance, workload, perf_gap, task_type, failure_risk]
        )
        y_base = np.clip(
            0.34 * urgency
            + 0.15 * difficulty
            + 0.11 * time_pressure
            + 0.14 * importance
            + 0.09 * workload
            + 0.11 * perf_gap
            + 0.06 * task_type
            + 0.06 * failure_risk
            + np.where((difficulty >= 90) & (failure_risk >= 30), min(10.0, missed_hard * 2.5), 0.0),
            5.0,
            100.0,
        )
        self._model.fit(X_base, y_base)

    def score_tasks(
        self,
        student: Student,
        subjects: Dict[int, Subject],
        tasks: List[Task],
        reference_time: Optional[datetime] = None,
    ) -> List[TaskPriorityResult]:
        """Score and rank all non-completed tasks using multi-factor reasoning + ML regression."""
        now = reference_time or datetime.now()
        active_tasks = [t for t in tasks if t.status != "Completed"]
        if not active_tasks:
            return []

        daily_hours = max(float(student.daily_study_hours or 3.0), 1.0)
        total_pending_hours = sum(max(0.25, t.estimated_hours - t.actual_hours) for t in active_tasks)
        subject_pending_hours: Dict[int, float] = {}
        for t in active_tasks:
            rem = max(0.25, t.estimated_hours - t.actual_hours)
            subject_pending_hours[t.subject_id] = subject_pending_hours.get(t.subject_id, 0.0) + rem

        feature_rows = []
        intermediate = []

        for task in active_tasks:
            subj = subjects.get(task.subject_id)
            subj_name = subj.name if subj else "General"
            subj_color = subj.color_hex if subj else "#6366F1"
            subj_importance = subj.importance_weight if subj else 3
            subj_score = subj.current_score if subj else 75.0

            remaining_hours = max(0.25, float(task.estimated_hours) - float(task.actual_hours))
            hours_left = (task.deadline - now).total_seconds() / 3600.0

            # 1. Deadline urgency (0-100): smooth exponential rise as deadline nears
            if hours_left <= 0:
                urgency_score = 100.0
            else:
                urgency_score = min(99.0, max(8.0, 100.0 * math.exp(-hours_left / 84.0)))

            # 2. Task difficulty (0-100)
            diff_weight = DIFFICULTY_WEIGHTS.get(task.difficulty, 1.6)
            difficulty_score = min(100.0, (diff_weight / 2.3) * 95.0)

            # 3. Estimated time vs daily capacity pressure (0-100)
            time_pressure_score = min(100.0, (remaining_hours / daily_hours) * 65.0)

            # 4. Subject importance (0-100)
            importance_score = min(100.0, (subj_importance / 5.0) * 100.0)

            # 5. Pending workload in subject & overall backlog (0-100)
            subj_load = subject_pending_hours.get(task.subject_id, remaining_hours)
            weekly_cap = daily_hours * 7.0
            workload_score = min(
                100.0,
                50.0 * (subj_load / max(total_pending_hours, 1.0)) + 50.0 * min(1.0, total_pending_hours / weekly_cap),
            )

            # 6. Student performance gap in subject (0-100)
            performance_gap_score = min(100.0, max(5.0, (100.0 - subj_score) * 1.45))

            # Task type and adaptive failure adjustments
            type_mult = TASK_TYPE_WEIGHTS.get(task.task_type, 1.1)
            type_score = min(100.0, (type_mult / 1.45) * 95.0)
            failure_risk_score = min(100.0, float(task.failure_count) * 30.0)

            rule_score = (
                PRIORITY_FACTOR_WEIGHTS["deadline_urgency"] * urgency_score
                + PRIORITY_FACTOR_WEIGHTS["task_difficulty"] * difficulty_score
                + PRIORITY_FACTOR_WEIGHTS["estimated_time"] * time_pressure_score
                + PRIORITY_FACTOR_WEIGHTS["subject_importance"] * importance_score
                + PRIORITY_FACTOR_WEIGHTS["pending_workload"] * workload_score
                + PRIORITY_FACTOR_WEIGHTS["student_performance_gap"] * performance_gap_score
            )
            # Apply task-type & past-miss sensitivity
            rule_score = min(100.0, rule_score * (0.94 + 0.08 * type_mult) + min(8.0, task.failure_count * 3.0))

            features = {
                "urgency_score": round(urgency_score, 2),
                "difficulty_score": round(difficulty_score, 2),
                "time_pressure_score": round(time_pressure_score, 2),
                "importance_score": round(importance_score, 2),
                "workload_score": round(workload_score, 2),
                "performance_gap_score": round(performance_gap_score, 2),
                "type_score": round(type_score, 2),
                "failure_risk_score": round(failure_risk_score, 2),
            }
            feature_rows.append([features[col] for col in self.FEATURE_COLUMNS])
            intermediate.append(
                {
                    "task": task,
                    "subj_name": subj_name,
                    "subj_color": subj_color,
                    "subj_score": subj_score,
                    "remaining_hours": remaining_hours,
                    "hours_left": hours_left,
                    "rule_score": rule_score,
                    "features": features,
                }
            )

        X_df = pd.DataFrame(feature_rows, columns=self.FEATURE_COLUMNS)
        ml_predictions = self._model.predict(X_df.values)

        results: List[TaskPriorityResult] = []
        for idx, item in enumerate(intermediate):
            task = item["task"]
            rule_score = float(item["rule_score"])
            ml_score = float(np.clip(ml_predictions[idx], 0.0, 100.0))
            final_score = round(min(100.0, max(1.0, 0.70 * rule_score + 0.30 * ml_score)), 1)
            label = priority_label_from_score(final_score)
            hours_left = item["hours_left"]
            is_urgent = hours_left <= 48.0 or final_score >= 78.0

            explanation = self._build_explanation(
                task=task,
                subject_name=item["subj_name"],
                subject_score=item["subj_score"],
                hours_left=hours_left,
                remaining_hours=item["remaining_hours"],
                final_score=final_score,
                factors=item["features"],
            )

            results.append(
                TaskPriorityResult(
                    task_id=task.id,
                    title=task.title,
                    subject_id=task.subject_id,
                    subject_name=item["subj_name"],
                    subject_color=item["subj_color"],
                    task_type=task.task_type,
                    difficulty=task.difficulty,
                    estimated_hours=task.estimated_hours,
                    remaining_hours=round(item["remaining_hours"], 2),
                    deadline=task.deadline,
                    hours_until_deadline=round(hours_left, 1),
                    status=task.status,
                    failure_count=task.failure_count,
                    priority_score=final_score,
                    rule_score=round(rule_score, 1),
                    ml_score=round(ml_score, 1),
                    priority_label=label,
                    is_urgent=is_urgent,
                    factor_breakdown=item["features"],
                    explanation=explanation,
                )
            )

        results.sort(key=lambda r: (-r.priority_score, r.hours_until_deadline))
        return results

    @staticmethod
    def _build_explanation(
        task: Task,
        subject_name: str,
        subject_score: float,
        hours_left: float,
        remaining_hours: float,
        final_score: float,
        factors: Dict[str, float],
    ) -> str:
        """Build a transparent, data-grounded explanation for the calculated priority."""
        reasons = []
        countdown = format_countdown(task.deadline)
        if hours_left <= 0:
            reasons.append(f"overdue deadline ({countdown})")
        elif hours_left <= 48:
            reasons.append(f"approaching deadline ({countdown})")
        else:
            reasons.append(f"deadline in {countdown}")

        if task.task_type == "Exam":
            reasons.append("high-stakes Exam preparation")
        elif task.difficulty == "Hard":
            reasons.append("Hard cognitive complexity")

        if subject_score < 75.0:
            reasons.append(f"{subject_name} score is {subject_score:.0f}% (needs reinforcement)")
        else:
            reasons.append(f"for {subject_name}")

        if remaining_hours >= 3.0:
            reasons.append(f"requires {remaining_hours:.1f}h remaining effort")

        if task.failure_count > 0:
            reasons.append(f"{task.failure_count} prior missed/delayed attempt(s)")

        top_factor = max(
            [
                ("urgency", factors["urgency_score"]),
                ("difficulty", factors["difficulty_score"]),
                ("subject importance", factors["importance_score"]),
                ("performance gap", factors["performance_gap_score"]),
            ],
            key=lambda pair: pair[1],
        )
        return (
            f"Priority {final_score:.1f}/100 driven primarily by {top_factor[0]} "
            f"({top_factor[1]:.0f}/100): " + ", ".join(reasons) + "."
        )

