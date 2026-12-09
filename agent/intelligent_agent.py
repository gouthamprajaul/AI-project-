"""Top-Level Intelligent Agent Orchestrator (Perception -> Reasoning -> Planning -> Action -> Feedback -> Memory)."""

import os
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select

from agent.adaptive_engine import AdaptiveEngine
from agent.agent_memory import AgentMemoryManager
from agent.decision_engine import DecisionEngine
from agent.priority_engine import PriorityEngine, TaskPriorityResult
from agent.study_planner import StudyPlanner
from database.db import DatabaseManager
from database.models import PerformanceRecord, Student, StudySchedule, Subject, Task, TaskHistory
from utils.helpers import format_countdown, format_hours


@dataclass
class AcademicState:
    """Snapshot of the student's academic environment perceived by the agent."""

    student: Student
    subjects: List[Subject]
    tasks: List[Task]
    prioritized_tasks: List[TaskPriorityResult]
    today_schedule: List[StudySchedule]
    progress: Dict[str, Any]
    memories: List[Dict[str, Any]]
    learned_session_cap: int
    effective_daily_hours: float


class StudyGeniusAgent:
    """Autonomous Academic Productivity Agent with closed-loop feedback and offline/LLM assistant."""

    INTENT_EXEMPLARS = {
        "study_today": [
            "what should i study today",
            "recommend my study plan for today",
            "what to focus on right now",
            "next study session",
        ],
        "first_assignment": [
            "which assignment should i complete first",
            "what is the highest priority task",
            "most urgent task or homework",
            "which task is top priority",
        ],
        "study_hours": [
            "how many hours should i study",
            "recommended daily study hours",
            "how much time do i need to finish my backlog",
            "workload hours needed",
        ],
        "weak_subjects": [
            "which subjects need more attention",
            "where am i struggling",
            "lowest performing subject",
            "which course needs more focus",
        ],
        "deadlines": [
            "what deadlines are approaching",
            "upcoming exams and due dates",
            "what is due soon",
            "show upcoming deadlines",
        ],
        "revision_plan": [
            "create a revision plan for my exams",
            "exam preparation strategy",
            "how should i prepare for upcoming exams",
            "build exam revision timetable",
        ],
        "adaptive_status": [
            "why did you change my schedule",
            "how did the agent adapt to missed tasks",
            "show adaptive feedback and memory",
        ],
    }

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager
        self.memory = AgentMemoryManager(db_manager)
        self.priority_engine = PriorityEngine()
        self.planner = StudyPlanner(db_manager)
        self.adaptive_engine = AdaptiveEngine(
            db_manager=db_manager,
            memory_manager=self.memory,
            priority_engine=self.priority_engine,
            planner=self.planner,
        )
        self.decision_engine = DecisionEngine(
            db_manager=db_manager,
            memory_manager=self.memory,
            priority_engine=self.priority_engine,
            planner=self.planner,
            adaptive_engine=self.adaptive_engine,
        )
        self._vectorizer, self._intent_labels, self._intent_matrix = self._fit_intent_classifier()

    def _fit_intent_classifier(self):
        """Train a lightweight TF-IDF intent matcher for the offline conversational engine."""
        phrases = []
        labels = []
        for intent, examples in self.INTENT_EXEMPLARS.items():
            for ex in examples:
                phrases.append(ex)
                labels.append(intent)
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        matrix = vectorizer.fit_transform(phrases)
        return vectorizer, labels, matrix

    # ------------------------------------------------------------------
    # 1. Perception & State Management
    # ------------------------------------------------------------------
    def perceive_state(self, student_id: int) -> Optional[AcademicState]:
        """Collect all relevant student data, progress, schedule, and memory."""
        with self.db.session_scope() as session:
            student = session.get(Student, student_id)
            if student is None:
                return None
            subjects = list(
                session.execute(select(Subject).where(Subject.student_id == student_id)).scalars().all()
            )
            tasks = list(
                session.execute(select(Task).where(Task.student_id == student_id)).scalars().all()
            )
            for t in tasks:
                if t.subject:
                    _ = t.subject.name

        prioritized = self.decision_engine.calculate_task_priority(student_id)
        today_schedule = self.planner.get_schedule_for_range(student_id, date.today(), date.today())
        progress = self.decision_engine.analyse_student_progress(student_id)
        memories = self.memory.recall(student_id)
        cap = self.memory.get_learned_session_cap(student_id)
        eff_hours = self.memory.get_effective_daily_hours(student_id, student.daily_study_hours)

        return AcademicState(
            student=student,
            subjects=subjects,
            tasks=tasks,
            prioritized_tasks=prioritized,
            today_schedule=today_schedule,
            progress=progress,
            memories=memories,
            learned_session_cap=cap,
            effective_daily_hours=eff_hours,
        )

    # ------------------------------------------------------------------
    # 2. Reasoning, Planning & Action
    # ------------------------------------------------------------------
    def run_agent_cycle(self, student_id: int, force_reschedule: bool = False) -> Dict[str, Any]:
        """Execute full Perception -> Reasoning -> Planning -> Action -> Memory cycle."""
        return self.decision_engine.decide_and_act(student_id, force_reschedule=force_reschedule)

    def generate_timetable(self, student_id: int, days: int = 7) -> Dict[str, Any]:
        """Explicitly regenerate the optimized timetable and log the action."""
        cycle_id = f"plan-{uuid.uuid4().hex[:8]}"
        summary = self.decision_engine.generate_study_schedule(student_id, days=days)
        scored = self.decision_engine.calculate_task_priority(student_id)
        top = scored[0] if scored else None
        self.decision_engine.save_agent_decision(
            student_id=student_id,
            cycle_id=cycle_id,
            tool_used="calculate_task_priority(), generate_study_schedule()",
            action_taken=f"Generated {days}-Day Optimized Study Timetable",
            reasoning=(
                f"Allocated {summary['study_slots_created']} non-overlapping study sessions "
                f"({summary['total_scheduled_hours']}h total) respecting {summary['daily_hours_budget']}h/day budget "
                f"and {summary['session_cap_minutes']}-min max continuous focus cap with 15-min breaks."
            ),
            recommendation=(
                f"Begin with '{top.title}' ({top.subject_name}) — Priority {top.priority_score:.1f}/100."
                if top
                else "No pending tasks require scheduling."
            ),
            selected_task=top,
            schedule_changes=f"Created {summary['study_slots_created']} study slots and {summary['break_slots_created']} breaks.",
            context_snapshot=summary,
        )
        return summary

    # ------------------------------------------------------------------
    # 3. Feedback & Closed-Loop Adaptation
    # ------------------------------------------------------------------
    def record_task_outcome(
        self,
        student_id: int,
        task_id: int,
        outcome: str,
        actual_hours: Optional[float] = None,
        schedule_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Process Completed or Missed outcome, update DB history, and adapt if missed."""
        cycle_id = f"fb-{uuid.uuid4().hex[:8]}"
        today = date.today()
        outcome_norm = outcome.strip().lower()

        with self.db.session_scope() as session:
            task = session.get(Task, task_id)
            if task is None or task.student_id != student_id:
                return {"success": False, "message": "Task not found."}

            subj_name = task.subject.name if task.subject else "General"
            hours_logged = float(actual_hours) if actual_hours is not None else float(task.estimated_hours)

            if outcome_norm == "completed":
                task.status = "Completed"
                task.actual_hours = round(task.actual_hours + hours_logged, 2)
                task.completed_at = datetime.now()
                task.priority_score = 0.0
                task.priority_label = "Low"

                if schedule_id:
                    slot = session.get(StudySchedule, schedule_id)
                    if slot:
                        slot.status = "Completed"
                else:
                    # Mark any active scheduled slots for this task today as Completed
                    today_slots = session.execute(
                        select(StudySchedule).where(
                            StudySchedule.student_id == student_id,
                            StudySchedule.task_id == task_id,
                            StudySchedule.schedule_date == today,
                            StudySchedule.status == "Scheduled",
                        )
                    ).scalars().all()
                    for s in today_slots:
                        s.status = "Completed"

                session.add(
                    TaskHistory(
                        student_id=student_id,
                        task_id=task.id,
                        task_title=task.title,
                        subject_name=subj_name,
                        event_type="Completed",
                        planned_hours=task.estimated_hours,
                        actual_hours=task.actual_hours,
                        difficulty=task.difficulty,
                        outcome_notes="Completed via StudyGenius feedback loop.",
                    )
                )

                # Update today's Performance_Records
                perf = session.execute(
                    select(PerformanceRecord).where(
                        PerformanceRecord.student_id == student_id,
                        PerformanceRecord.record_date == today,
                    )
                ).scalar_one_or_none()
                if perf:
                    perf.studied_hours = round(perf.studied_hours + hours_logged, 2)
                    perf.tasks_completed += 1
                    perf.productivity_score = min(
                        100.0,
                        round((perf.studied_hours / max(perf.planned_hours, 1.0)) * 85.0 + perf.tasks_completed * 8.0, 1),
                    )
                else:
                    student = session.get(Student, student_id)
                    planned = student.daily_study_hours if student else 4.0
                    session.add(
                        PerformanceRecord(
                            student_id=student_id,
                            record_date=today,
                            planned_hours=planned,
                            studied_hours=hours_logged,
                            tasks_completed=1,
                            tasks_missed=0,
                            productivity_score=min(100.0, round((hours_logged / max(planned, 1.0)) * 90.0, 1)),
                            focus_rating=4,
                            notes="Logged completion via dashboard",
                        )
                    )

                # Positive reinforcement on subject score slightly
                if task.subject and task.subject.current_score < 98.0:
                    task.subject.current_score = round(min(99.0, task.subject.current_score + 1.0), 1)

                task_title = task.title

            elif outcome_norm == "missed":
                task.failure_count += 1
                task.status = "Pending"
                if schedule_id:
                    slot = session.get(StudySchedule, schedule_id)
                    if slot:
                        slot.status = "Missed"

                session.add(
                    TaskHistory(
                        student_id=student_id,
                        task_id=task.id,
                        task_title=task.title,
                        subject_name=subj_name,
                        event_type="Missed",
                        planned_hours=hours_logged,
                        actual_hours=0.0,
                        difficulty=task.difficulty,
                        outcome_notes="Student marked scheduled session/task as missed.",
                    )
                )

                perf = session.execute(
                    select(PerformanceRecord).where(
                        PerformanceRecord.student_id == student_id,
                        PerformanceRecord.record_date == today,
                    )
                ).scalar_one_or_none()
                if perf:
                    perf.tasks_missed += 1
                    perf.productivity_score = max(25.0, round(perf.productivity_score - 8.0, 1))
                else:
                    student = session.get(Student, student_id)
                    planned = student.daily_study_hours if student else 4.0
                    session.add(
                        PerformanceRecord(
                            student_id=student_id,
                            record_date=today,
                            planned_hours=planned,
                            studied_hours=0.0,
                            tasks_completed=0,
                            tasks_missed=1,
                            productivity_score=55.0,
                            focus_rating=3,
                            notes="Logged missed session",
                        )
                    )
                task_title = task.title
            else:
                return {"success": False, "message": f"Unsupported outcome: {outcome}"}

        if outcome_norm == "completed":
            # Re-score remaining tasks & refresh schedule
            scored = self.decision_engine.calculate_task_priority(student_id)
            schedule_summary = self.decision_engine.generate_study_schedule(student_id, days=7)
            self.decision_engine.save_agent_decision(
                student_id=student_id,
                cycle_id=cycle_id,
                tool_used="calculate_task_priority(), generate_study_schedule()",
                action_taken=f"Processed Completion: {task_title}",
                reasoning=f"Logged completion ({hours_logged:.1f}h) for '{task_title}' and updated remaining priority queue.",
                recommendation=(
                    f"Great momentum! Next recommended task: '{scored[0].title}' ({scored[0].priority_score:.1f}/100)."
                    if scored
                    else "All tasks completed!"
                ),
                selected_task=scored[0] if scored else None,
                schedule_changes=f"Rebalanced {schedule_summary['study_slots_created']} upcoming slots.",
            )
            return {
                "success": True,
                "outcome": "Completed",
                "message": f"Marked '{task_title}' as completed and rebalanced your remaining timetable.",
                "schedule_summary": schedule_summary,
            }

        # Missed outcome triggers Adaptive Engine automatically
        adaptation = self.adaptive_engine.adapt_and_reschedule(student_id, cycle_id=cycle_id)
        return {
            "success": True,
            "outcome": "Missed",
            "message": f"Logged missed attempt for '{task_title}'. Adaptive AI recalibrated your plan.",
            "adaptation": adaptation,
        }

    # ------------------------------------------------------------------
    # 4. Conversational Study Assistant (Offline Engine + Optional LLM)
    # ------------------------------------------------------------------
    def answer_query(
        self,
        student_id: int,
        user_query: str,
        api_key: Optional[str] = None,
        api_base: str = "https://api.openai.com/v1",
        model_name: str = "gpt-4o-mini",
    ) -> Dict[str, Any]:
        """Answer student questions grounded in real SQLite data, offline first with optional LLM."""
        state = self.perceive_state(student_id)
        if state is None:
            return {
                "answer": "No active student profile found. Please create your profile or load sample data first.",
                "mode": "Offline Rule + ML Engine",
                "intent": "no_profile",
            }

        offline_answer, intent = self._generate_offline_response(state, user_query)

        effective_key = (api_key or os.environ.get("OPENAI_API_KEY", "")).strip()
        if effective_key:
            llm_reply = self._try_llm_enhancement(
                state=state,
                user_query=user_query,
                grounded_summary=offline_answer,
                api_key=effective_key,
                api_base=api_base,
                model_name=model_name,
            )
            if llm_reply:
                return {
                    "answer": llm_reply,
                    "mode": f"LLM-Enhanced ({model_name})",
                    "intent": intent,
                }

        return {
            "answer": offline_answer,
            "mode": "Offline Decision Engine",
            "intent": intent,
        }

    def _classify_intent(self, query: str) -> str:
        q_lower = query.lower().strip()
        # Direct keyword safeguards before TF-IDF fallback
        if any(k in q_lower for k in ("revision", "exam", "midterm", "final")):
            return "revision_plan"
        if any(k in q_lower for k in ("deadline", "due", "approaching")):
            return "deadlines"
        if any(k in q_lower for k in ("how many hours", "hours should", "study hours", "time needed")):
            return "study_hours"
        if any(k in q_lower for k in ("subject", "attention", "weak", "struggling")):
            return "weak_subjects"
        if any(k in q_lower for k in ("first", "which assignment", "top priority")):
            return "first_assignment"
        if any(k in q_lower for k in ("adapt", "reschedule", "why did you change", "memory")):
            return "adaptive_status"

        q_vec = self._vectorizer.transform([q_lower])
        sims = cosine_similarity(q_vec, self._intent_matrix)[0]
        best_idx = int(np.argmax(sims))
        if sims[best_idx] >= 0.15:
            return self._intent_labels[best_idx]
        return "study_today"

    def _generate_offline_response(self, state: AcademicState, query: str) -> tuple[str, str]:
        """Synthesize precise, data-grounded answers using the internal agent state."""
        intent = self._classify_intent(query)
        tasks = state.prioritized_tasks
        prog = state.progress
        student = state.student

        if not tasks and intent != "adaptive_status":
            return (
                f"Hi **{student.name}**, you currently have **0 pending tasks**! "
                f"Your overall completion is **{prog['completion_pct']}%** ({prog['completed_count']} completed). "
                "Add a new task in Task Manager whenever you're ready for a fresh plan.",
                intent,
            )

        if intent == "study_today":
            top_three = tasks[:3]
            today_study_slots = [s for s in state.today_schedule if s.slot_type == "Study"]
            lines = [
                f"### Today's AI Recommendation for {student.name}",
                f"Based on your **{student.daily_study_hours}h/day** target (effective adaptive load: **{state.effective_daily_hours}h**) and preferred **{student.preferred_study_time}** window:",
                "",
            ]
            if today_study_slots:
                lines.append("**Scheduled Blocks for Today:**")
                for s in today_study_slots[:5]:
                    raw_title = s.task.title if s.task else "Study Session"
                    title = raw_title.replace("*", "&#42;")
                    lines.append(f"- `{s.start_time} - {s.end_time}` ({s.duration_minutes} mins): **{title}** — *{s.status}*")
            else:
                lines.append("**Top Priority Tasks to Start Today:**")
                for i, t in enumerate(top_three, 1):
                    safe_t = t.title.replace("*", "&#42;")
                    lines.append(
                        f"{i}. **{safe_t}** ({t.subject_name}) — Priority **{t.priority_score:.1f}/100** | {format_countdown(t.deadline)} | Est. {format_hours(t.remaining_hours)}"
                    )
            top = tasks[0]
            safe_top = top.title.replace("*", "&#42;")
            lines.extend(
                [
                    "",
                    f"**Why start with {safe_top}?** {top.explanation.replace('*', '&#42;')}",
                    f"Use focused **{state.learned_session_cap}-minute** blocks with 15-minute breaks.",
                ]
            )
            return "\n".join(lines), intent

        if intent == "first_assignment":
            assignments = [t for t in tasks if t.task_type in ("Assignment", "Project")]
            target = assignments[0] if assignments else tasks[0]
            safe_target_title = target.title.replace("*", "&#42;")
            lines = [
                f"### Top Priority Task to Complete First",
                f"You should start with **{safe_target_title}** ({target.subject_name}, *{target.task_type}*).",
                "",
                f"- **Priority Score:** {target.priority_score:.1f}/100 (`{target.priority_label}`)",
                f"- **Deadline:** {target.deadline.strftime('%b %d, %I:%M %p')} ({format_countdown(target.deadline)})",
                f"- **Remaining Effort:** {format_hours(target.remaining_hours)} | **Difficulty:** {target.difficulty}",
                f"- **Agent Reasoning:** {target.explanation.replace('*', '&#42;')}",
            ]
            if len(tasks) > 1 and tasks[0].task_id != target.task_id:
                safe_top_title = tasks[0].title.replace("*", "&#42;")
                lines.append(
                    f"\n*Note: Overall highest urgency item across all task types is **{safe_top_title}** ({tasks[0].task_type}, score {tasks[0].priority_score:.1f}).*"
                )
            return "\n".join(lines), intent

        if intent == "study_hours":
            pending_hrs = prog["pending_hours"]
            urgent_hrs = sum(t.remaining_hours for t in tasks if t.hours_until_deadline <= 72)
            days_needed = round(pending_hrs / max(state.effective_daily_hours, 1.0), 1)
            recommended_today = round(
                min(student.daily_study_hours + 1.0, max(state.effective_daily_hours, urgent_hrs / 2.0)), 1
            )
            return "\n".join(
                [
                    f"### Recommended Study Hours Analysis",
                    f"- **Configured Daily Availability:** {student.daily_study_hours:.1f} hrs/day",
                    f"- **Adaptive Daily Target:** {state.effective_daily_hours:.1f} hrs/day (session cap: {state.learned_session_cap} mins)",
                    f"- **Total Pending Backlog:** {pending_hrs:.1f} hrs across {prog['pending_count']} tasks (~{days_needed} days at current pace)",
                    f"- **Urgent 72-Hour Workload:** {urgent_hrs:.1f} hrs",
                    "",
                    f"**Recommendation:** Study **{recommended_today:.1f} hours today**, split into {state.learned_session_cap}-minute blocks with 15-minute breaks to prevent cognitive fatigue.",
                ]
            ), intent

        if intent == "weak_subjects":
            ranked = prog["subject_health"]
            lines = ["### Subjects Requiring Highest Attention", ""]
            for idx, s in enumerate(ranked[:4], 1):
                lines.append(
                    f"{idx}. **{s['subject']} ({s['code']})** — Current Score: **{s['current_score']:.1f}%** | Pending Tasks: **{s['pending_tasks']}** | Missed Attempts: **{s['missed_attempts']}** | Attention Index: **{s['attention_score']:.1f}**"
                )
            top_subj = ranked[0] if ranked else None
            if top_subj:
                lines.append(
                    f"\n**Action Plan:** Allocate extra review sessions to **{top_subj['subject']}** first, as it combines a {top_subj['current_score']:.1f}% score with {top_subj['pending_tasks']} pending item(s)."
                )
            return "\n".join(lines), intent

        if intent == "deadlines":
            upcoming = sorted(tasks, key=lambda t: t.hours_until_deadline)[:6]
            lines = ["### Upcoming Academic Deadlines", ""]
            for t in upcoming:
                urgency_tag = "URGENT" if t.hours_until_deadline <= 48 else t.priority_label
                safe_t = t.title.replace("*", "&#42;")
                lines.append(
                    f"- **{safe_t}** (*{t.subject_name}*, {t.task_type}) — Due **{t.deadline.strftime('%b %d, %I:%M %p')}** ({format_countdown(t.deadline)}) | Priority: **{t.priority_score:.1f}** [`{urgency_tag}`]"
                )
            return "\n".join(lines), intent

        if intent == "revision_plan":
            exam_tasks = [t for t in tasks if t.task_type in ("Exam", "Revision")]
            targets = exam_tasks if exam_tasks else tasks[:4]
            lines = [
                "### Personalized Exam & Revision Plan",
                f"Prepared using your **{state.learned_session_cap}-minute** deep-focus cap and **{state.effective_daily_hours:.1f}h/day** capacity:",
                "",
            ]
            today = date.today()
            for day_idx, item in enumerate(targets[:5]):
                plan_day = today + timedelta(days=min(day_idx, max(0, int(max(1, item.hours_until_deadline // 24) - 1))))
                lines.append(
                    f"- **{plan_day.strftime('%a, %b %d')} — {item.subject_name}:** `{item.title}` ({format_hours(item.remaining_hours)}, {item.difficulty}) -> Split into {max(1, int(np.ceil((item.remaining_hours * 60) / state.learned_session_cap)))} focused block(s) + active recall summary."
                )
            lines.append("\n**Tip:** Complete practice problems before passive reading, and test yourself 24 hours before each exam.")
            return "\n".join(lines), intent

        # adaptive_status
        lines = [
            "### Adaptive Agent Memory & Adjustments",
            f"- **Current Session Cap:** {state.learned_session_cap} minutes continuous study",
            f"- **Effective Daily Load:** {state.effective_daily_hours:.1f} hrs/day (profile setting: {student.daily_study_hours:.1f} hrs/day)",
            "",
        ]
        if state.memories:
            lines.append("**Stored Behavioral Memories:**")
            for mem in state.memories[:5]:
                reason = mem["value"].get("reason", str(mem["value"]))
                lines.append(
                    f"- `{mem['memory_key']}` ({mem['memory_type']}, confidence {mem['confidence']:.0%}): {reason}"
                )
        else:
            lines.append("No negative patterns recorded yet. Keep completing scheduled blocks!")
        return "\n".join(lines), intent

    def _try_llm_enhancement(
        self,
        state: AcademicState,
        user_query: str,
        grounded_summary: str,
        api_key: str,
        api_base: str,
        model_name: str,
    ) -> Optional[str]:
        """Optionally refine the grounded response via an OpenAI-compatible chat completion API."""
        url = f"{api_base.rstrip('/')}/chat/completions"
        system_prompt = (
            "You are STUDYGENIUS AI, an intelligent academic productivity companion. "
            "Use ONLY the verified student data provided below. Do not invent deadlines, scores, or tasks. "
            "Keep your response structured, encouraging, and concise."
        )
        user_prompt = (
            f"Student Question: {user_query}\n\n"
            f"Verified Agent Data & Analysis:\n{grounded_summary}\n\n"
            f"Student Goal: {state.student.academic_goal} (Target GPA: {state.student.target_gpa})"
        )
        try:
            resp = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model_name,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 500,
                },
                timeout=12,
            )
            if resp.status_code == 200:
                data = resp.json()
                content = data["choices"][0]["message"]["content"].strip()
                if content:
                    return content
        except Exception:
            return None
        return None

