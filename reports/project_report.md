# STUDYGENIUS AI – Intelligent Student Productivity Agent

---

## 1. Title Page

**Project Title:** STUDYGENIUS AI – Intelligent Student Productivity Agent  
**Tagline:** Your Intelligent Academic Companion  
**Domain:** Artificial Intelligence / Intelligent Software Agents / Educational Technology  
**Technology Stack:** Python 3.13, Streamlit, Scikit-learn, Pandas, NumPy, SQLAlchemy, SQLite, Plotly  
**Submission Type:** College Academic Project Report  
**Version:** 1.0.0  

---

## 2. Abstract

Modern college students juggle concurrent deadlines across multiple subjects—assignments, laboratory submissions, projects, revisions, and high-stakes examinations—while managing limited daily study hours and varying subject difficulty. Conventional task managers act as passive lists that require manual sorting and fail to adapt when students fall behind.

**STUDYGENIUS AI** addresses this gap by implementing a genuine, software-based Intelligent AI Agent. Built around a seven-stage closed-loop agent architecture (**Perception, State Management, Reasoning, Planning, Action, Feedback, and Memory**), the system continuously observes the student's profile, subject scores, pending workload, and historical execution records stored in an 8-table relational SQLite database. Its hybrid Decision-Making Engine combines a six-factor deterministic priority matrix with a Scikit-learn `RandomForestRegressor` calibrated on historical task misses to rank pending tasks with transparent, human-readable explanations. An automated Study Planner transforms those priorities into non-overlapping daily and weekly schedules with restorative breaks, while an Adaptive AI Engine detects repeated misses on difficult tasks, reduces unrealistic continuous study blocks in long-term memory, decomposes oversized tasks into smaller milestones, and recalculates the remaining timetable. A built-in conversational Study Assistant works 100% offline using TF-IDF intent classification and live database grounding, with optional OpenAI-compatible LLM enhancement. End-to-end automated testing (`7/7` passing test suites) confirms reliable decision-making, adaptation, and persistence across application restarts.

---

## 3. Problem Statement

Students frequently struggle with academic overload not because they lack effort, but because they lack dynamic, data-driven workload orchestration:
1. **Static Task Lists:** Existing reminder apps sort strictly by due date or manual order, ignoring task difficulty, estimated effort, subject weight, and the student's current academic score in each subject.
2. **Unrealistic Time Allocation:** Students often schedule oversized study blocks (e.g., 3–4 hours continuously on hard subjects), leading to cognitive fatigue, abandoned sessions, and cascading missed deadlines.
3. **No Closed-Loop Adaptation:** When a study session is missed, conventional calendars leave the overdue block static instead of automatically reprioritizing, breaking down complex tasks, and recalculating remaining capacity.
4. **Opaque Recommendations:** Generic AI chatbots give advice detached from the student's actual deadlines, pending hours, and performance history.

Therefore, there is a need for an autonomous, explainable, locally persistent AI productivity agent that actively plans, explains, monitors, and adapts to a student's real academic state.

---

## 4. Objectives

- Design and implement a modular, object-oriented **Intelligent AI Agent** following the Perception → State → Reasoning → Planning → Action → Feedback → Memory lifecycle.
- Compute explainable task priority scores (`0–100`) using deadline urgency, difficulty, estimated time, subject importance, pending workload, and subject performance gap via hybrid rule-based + Scikit-learn regression modeling.
- Automatically generate non-overlapping daily and weekly timetables respecting daily study hour budgets, preferred study windows, continuous-focus limits, and restorative breaks.
- Implement closed-loop **adaptive learning** that detects missed sessions, decomposes struggling tasks into smaller sub-tasks, updates behavioral parameters in `Agent_Memory`, and regenerates the remaining schedule.
- Provide an interactive **offline-first AI Study Assistant** grounded in live SQLite data, with optional LLM API enhancement.
- Deliver a modern dark-themed Streamlit dashboard with interactive Plotly analytics and full decision transparency via an Agent Activity Log.

---

## 5. Existing System

| Existing Solution Category | Examples | Limitations |
| --- | --- | --- |
| Simple To-Do Lists | Google Tasks, Todoist, Apple Reminders | Passive storage; no multi-factor priority scoring, no automatic timetable allocation, no failure adaptation. |
| Static Calendars | Google Calendar, Notion Templates | Manual time-blocking; missed blocks are not automatically detected, split, or rescheduled. |
| Generic LLM Chatbots | Standard web chat assistants | Stateless relative to local deadlines and grades; prone to generic advice unless manually prompted with full context each time. |

---

## 6. Proposed System

**STUDYGENIUS AI** replaces passive tracking with an active, stateful **Autonomous Academic Agent**:
- **Persistent Academic World Model:** All student preferences, subjects, tasks, schedules, execution history, long-term behavioral memories, decision traces, and daily performance records reside in SQLite (`studygenius.db`).
- **Autonomous Tool Selection:** The `DecisionEngine` inspects academic state and invokes specialized tools (`analyse_student_progress()`, `reschedule_incomplete_tasks()`, `calculate_task_priority()`, `get_upcoming_deadlines()`, `generate_study_schedule()`, `save_agent_decision()`).
- **Explainability First:** Every priority score, selected "Next Best Task," and adaptive schedule revision is accompanied by causal reasoning derived directly from stored metrics.
- **Self-Contained Offline Reliability:** Works seamlessly without internet access or external API keys, making it dependable for college demonstration and daily student use.

---

## 7. System Architecture

```mermaid
flowchart TD
    UI["Streamlit Frontend (7 Interactive Views + Plotly + Custom Dark CSS)"]
    Agent["StudyGeniusAgent Orchestrator (agent/intelligent_agent.py)"]
    DE["DecisionEngine (Tool Selection & Reasoning)"]
    PE["PriorityEngine (Rule Matrix + Scikit-learn RandomForest)"]
    SP["StudyPlanner (Non-Overlapping Timetable & Breaks)"]
    AE["AdaptiveEngine (Miss Detection & Task Decomposition)"]
    MM["AgentMemoryManager (Long-Term Memory & Decision Log)"]
    DB[("SQLite Database via SQLAlchemy ORM (8 Relational Tables)")]

    UI --> Agent
    Agent --> DE
    DE --> PE
    DE --> SP
    DE --> AE
    DE --> MM
    PE --> DB
    SP --> DB
    AE --> DB
    MM --> DB
```

---

## 8. Technologies Used

| Layer | Technology | Purpose |
| --- | --- | --- |
| **Frontend & Visualization** | Streamlit `1.68+`, Custom CSS, HTML, Plotly `7.2+` | Multi-page dark-themed dashboard, responsive cards, interactive timelines, bar/donut/area charts. |
| **Backend Architecture** | Python `3.13`, OOP modular design | Clean separation across `agent/`, `database/`, `modules/`, and `utils/`. |
| **Machine Learning & Data** | Scikit-learn (`RandomForestRegressor`, `TfidfVectorizer`), Pandas, NumPy | Hybrid priority scoring, historical failure calibration, and offline conversational intent matching. |
| **Database & Persistence** | SQLite, SQLAlchemy `2.1+` | Relational schema with foreign keys, cascade rules, and transactional session management. |
| **Testing** | Pytest, Streamlit `AppTest` | End-to-end verification of all 9 agent scenarios and full UI rendering. |

---

## 9. Agent Architecture and Working

STUDYGENIUS AI implements a 7-component intelligent agent loop inside `agent/intelligent_agent.py`:

1. **Perception (`perceive_state`)**: Reads the student's profile, subjects, current scores, tasks, today's schedule, performance records, and stored memories from SQLite.
2. **State Management (`AcademicState`)**: Consolidates perceived records into a structured state snapshot capturing pending workload hours, learned session caps, and effective daily study capacity.
3. **Reasoning (`DecisionEngine`)**: Evaluates urgency and adaptive needs, selects the appropriate agent tools, and ranks every pending task using `PriorityEngine`.
4. **Planning (`StudyPlanner`)**: Allocates ranked tasks into conflict-free time blocks within the student's preferred study windows while inserting 15-minute breaks.
5. **Action (`run_agent_cycle`, `generate_timetable`)**: Persists updated priority scores, saves generated schedule slots, selects the best next task, and writes an explainable `Agent_Decisions` entry.
6. **Feedback (`record_task_outcome`)**: Processes user completion or missed-session events, updates `Performance_Records` and `Task_History`, and invokes `AdaptiveEngine` whenever work is missed.
7. **Memory (`AgentMemoryManager`)**: Stores learned constraints (e.g., `hard_task_session_cap`, `daily_capacity_adjustment`) with confidence scores and observation counts in `Agent_Memory`.

### Agent Tool Registry
- `get_pending_tasks(student_id)`
- `calculate_task_priority(student_id)`
- `get_upcoming_deadlines(student_id, within_hours=72)`
- `generate_study_schedule(student_id, days=7)`
- `reschedule_incomplete_tasks(student_id)`
- `analyse_student_progress(student_id)`
- `save_agent_decision(...)`

---

## 10. Algorithms and Decision-Making Logic

### 10.1 Hybrid Task Priority Scoring (`PriorityEngine`)
For each non-completed task, six normalized domain factors (`0–100`) are computed:
1. **Deadline Urgency (`w = 0.34`)**: `100.0` if overdue, otherwise exponential decay `100 * exp(-hours_left / 84.0)`.
2. **Task Difficulty (`w = 0.16`)**: Mapped from `Easy (1.0)`, `Medium (1.6)`, `Hard (2.3)`.
3. **Estimated Time Pressure (`w = 0.12`)**: Ratio of remaining task hours to daily study budget.
4. **Subject Importance (`w = 0.16`)**: Scaled from `1–5` subject weight.
5. **Pending Workload (`w = 0.10`)**: Subject backlog share plus weekly capacity utilization ratio.
6. **Performance Gap (`w = 0.12`)**: `(100 - subject.current_score) * 1.45`, prioritizing weaker subjects.

A deterministic weighted rule score (`rule_score`) is blended with a Scikit-learn `RandomForestRegressor` prediction (`ml_score`) calibrated on student `Task_History`:

$$\text{Priority Score} = 0.70 \times \text{Rule Score} + 0.30 \times \text{ML Score}$$

Scores map to priority tiers: `Critical (>= 80)`, `High (>= 62)`, `Medium (>= 40)`, and `Low (< 40)`.

### 10.2 Adaptive Scheduling Algorithm (`StudyPlanner`)
1. Preserves any already `Completed` slots on the planning horizon.
2. Iterates across each day in the horizon (`3`, `5`, or `7` days) within the student's `PREFERRED_TIME_WINDOWS`.
3. Picks the highest-priority task whose remaining duration `>= 30` minutes (prioritizing tasks due within 2 days).
4. Caps continuous study blocks at the learned session cap (default `90` mins; `60` or `45` mins when adaptive fatigue is detected), snaps blocks to 15-minute increments, checks interval overlap, and inserts `15`-minute `Break` slots between consecutive blocks.

### 10.3 Adaptive Feedback & Task Decomposition (`AdaptiveEngine`)
When a scheduled slot is overdue or `record_task_outcome(..., "missed")` is triggered:
1. Marks overdue `Scheduled` slots as `Missed`, increments `task.failure_count`, and records `Task_History`.
2. Any non-split pending task with `failure_count >= 2` and `remaining_hours >= 2.5` is automatically decomposed into 2–3 manageable sub-sessions (`Part 1: Core Concepts & Outline`, `Part 2: Guided Problem Solving`, `Part 3: Review & Final Polish`).
3. Updates `Agent_Memory` to tighten continuous block caps (`60` or `45` mins) and calibrate daily capacity (`capacity_factor` `0.85–0.92`), then regenerates the remaining 7-day timetable and logs the adaptation in `Agent_Decisions`.

---

## 11. Database Design

The SQLite database (`studygenius.db`) contains 8 relational tables managed by SQLAlchemy ORM with `PRAGMA foreign_keys=ON`:

```mermaid
erDiagram
    Students ||--o{ Subjects : tracks
    Students ||--o{ Tasks : owns
    Subjects ||--o{ Tasks : categorizes
    Students ||--o{ Study_Schedules : has
    Tasks ||--o{ Study_Schedules : scheduled_in
    Students ||--o{ Task_History : logs
    Tasks ||--o{ Task_History : references
    Students ||--o{ Agent_Memory : learns
    Students ||--o{ Agent_Decisions : audits
    Students ||--o{ Performance_Records : measures
    Subjects ||--o{ Performance_Records : tracks
```

| Table | Key Columns | Purpose |
| --- | --- | --- |
| `Students` | `id`, `name`, `academic_goal`, `target_gpa`, `daily_study_hours`, `preferred_study_time`, `learning_pace` | Student profile & study constraints |
| `Subjects` | `id`, `student_id`, `name`, `code`, `difficulty_level`, `importance_weight`, `current_score`, `color_hex` | Tracked courses & academic scores |
| `Tasks` | `id`, `student_id`, `subject_id`, `title`, `task_type`, `difficulty`, `estimated_hours`, `actual_hours`, `deadline`, `status`, `priority_score`, `failure_count`, `parent_task_id` | Academic workload & priority state |
| `Study_Schedules` | `id`, `student_id`, `task_id`, `schedule_date`, `start_time`, `end_time`, `duration_minutes`, `slot_type`, `status` | Generated daily & weekly timetable |
| `Task_History` | `id`, `student_id`, `task_id`, `event_type`, `planned_hours`, `actual_hours`, `difficulty`, `outcome_notes` | Immutable execution audit trail |
| `Agent_Memory` | `id`, `student_id`, `memory_type`, `memory_key`, `memory_value`, `confidence`, `observation_count` | Learned behavioral adaptations |
| `Agent_Decisions` | `id`, `student_id`, `cycle_id`, `tool_used`, `action_taken`, `selected_task_id`, `priority_score`, `reasoning`, `recommendation` | Explainable decision history |
| `Performance_Records` | `id`, `student_id`, `record_date`, `planned_hours`, `studied_hours`, `tasks_completed`, `tasks_missed`, `productivity_score` | Daily productivity metrics |

---

## 12. Module Descriptions

1. **Dashboard (`modules/dashboard.py`)**: Central command view showing KPI cards, AI Agent Next Best Action banner, Today's Study Schedule with inline Complete/Missed actions, Upcoming Deadlines, and Weekly Productivity Trend.
2. **Student Profile (`modules/profile.py`)**: Profile configuration, Subject CRUD (add/update score/delete with duplicate validation), and Sample Dataset load/clear controls.
3. **Intelligent Task Manager (`modules/task_manager.py`)**: Full task creation, filtering, search, inline edit popover, delete, and status updates synced with priority recalculation.
4. **AI Decision-Making Engine (`modules/study_planner_view.py` - Tab 1)**: Visualizes multi-factor component breakdown, Rule vs. ML scores, and full ranked priority table.
5. **Intelligent Study Planner (`modules/study_planner_view.py` - Tab 2)**: Interactive 3/5/7-day timetable generator with Plotly Gantt timeline and per-slot completion controls.
6. **Adaptive AI Agent (`modules/study_planner_view.py` - Tab 3)**: Displays missed-task detection, learned session caps, behavioral memory cards, and one-click adaptive rescheduling.
7. **AI Study Assistant (`modules/study_assistant.py`)**: Offline-capable conversational interface answering schedule, priority, workload, weak-subject, deadline, and exam revision queries using real SQLite data, plus optional LLM settings.
8. **Performance Analytics (`modules/analytics.py`)**: Interactive Plotly charts for planned vs. actual hours, completion donut, subject performance bars, productivity area trend, and task history table.
9. **Agent Activity Log (`modules/activity_log.py`)**: Searchable timeline of every decision cycle, tools invoked, reasoning, recommendation, schedule changes, and memory snapshot.

---

## 13. Implementation

The project follows clean separation of concerns:
- `app.py` bootstraps SQLite on first run, seeds realistic sample data (`5` subjects, `10` tasks, `7` days of performance records), runs the initial autonomous agent cycle, loads `assets/style.css`, and routes sidebar navigation.
- `config.py` centralizes weights, time windows, difficulty/type multipliers, and theme tokens.
- `database/db.py` enforces SQLite foreign keys and provides a rollback-safe `session_scope()` context manager.
- `utils/helpers.py` provides input validation (`validate_non_empty`, `validate_positive_float`, `validate_deadline`) and XSS-safe HTML escaping (`safe_escape`) for custom cards.

---

## 14. Testing and Results

Automated verification was executed using `pytest` across both backend agent workflows (`tests/test_agent_workflow.py`) and full Streamlit UI rendering (`tests/test_streamlit_ui.py` via `streamlit.testing.v1.AppTest`).

| Test Scenario | Test Case | Result |
| --- | --- | --- |
| 1 & 2: Add task & prioritize different deadlines | `test_1_and_2_add_task_and_prioritize_deadlines` | **PASSED** — Urgent 10h exam scored strictly higher than 18-day easy revision and flagged `is_urgent=True`. |
| 3: Generate conflict-free timetable | `test_3_generate_non_overlapping_timetable` | **PASSED** — Created non-overlapping 7-day study & break slots respecting daily budget. |
| 4: Complete scheduled task | `test_4_complete_scheduled_task` | **PASSED** — Updated `Tasks`, `Study_Schedules`, `Task_History`, and `Performance_Records`. |
| 5 & 6: Miss task & adaptive reschedule | `test_5_and_6_miss_task_and_adaptive_reschedule` | **PASSED** — Detected repeated misses on Hard task, tightened session cap (`<= 60` mins), split task into smaller micro-sessions, and regenerated timetable. |
| 7: Offline AI Study Assistant queries | `test_7_ai_assistant_offline_queries` | **PASSED** — All 6 core student questions answered accurately in `Offline Decision Engine` mode using live data. |
| 8 & 9: Decision memory & restart persistence | `test_8_and_9_memory_decisions_and_restart_persistence` | **PASSED** — Fresh `DatabaseManager` and `StudyGeniusAgent` instances restored student state, memories, decisions, and schedules from SQLite. |
| Full UI verification (all 7 pages + buttons) | `test_all_pages_render_and_interact_without_errors` | **PASSED** — All 7 navigation views, `Run AI Agent`, and assistant quick-prompt buttons rendered with 0 exceptions. |

**Observed Command Output:** `7 passed in 4.36s` via `python -m pytest -v`.

---

## 15. Screenshots

1. **Dashboard Overview** (`../screenshots/01_dashboard.png`)  
   ![Dashboard](../screenshots/01_dashboard.png)

2. **AI Decision Engine & Priority Matrix** (`../screenshots/02_decision_planner.png`)  
   ![AI Decision Engine](../screenshots/02_decision_planner.png)

3. **Daily & Weekly Timetable** (`../screenshots/08_weekly_timetable.png`)  
   ![Weekly Timetable](../screenshots/08_weekly_timetable.png)

4. **Intelligent Task Manager** (`../screenshots/03_task_manager.png`)  
   ![Task Manager](../screenshots/03_task_manager.png)

5. **AI Study Assistant** (`../screenshots/04_study_assistant.png`)  
   ![AI Study Assistant](../screenshots/04_study_assistant.png)

6. **Performance Analytics** (`../screenshots/05_analytics.png`)  
   ![Performance Analytics](../screenshots/05_analytics.png)

7. **Agent Activity Log & Memory** (`../screenshots/06_activity_log.png`)  
   ![Agent Activity Log](../screenshots/06_activity_log.png)

8. **Student Profile & Subjects** (`../screenshots/07_student_profile.png`)  
   ![Student Profile](../screenshots/07_student_profile.png)

---

## 16. Advantages and Limitations

### Advantages
- **Genuine Closed-Loop Agency:** Observes, reasons, schedules, logs explanations, and adapts automatically when tasks are missed.
- **Transparent & Auditable:** Every recommendation shows exact rule and ML scores plus causal explanations in `Agent_Decisions`.
- **Zero-Dependency Offline Intelligence:** Works completely offline without paid API keys while supporting optional OpenAI-compatible enhancement.
- **Persistent Local Storage:** All 8 SQLite tables survive application restarts cleanly.

### Limitations
- Single-user local workspace orientation (no multi-tenant authentication server).
- The `RandomForestRegressor` initially blends domain-grounded synthetic priors with student history until the student accumulates a larger personal history dataset.
- Does not yet sync two-way with external university LMS portals or Google Calendar APIs.

---

## 17. Future Enhancements

- **Two-Way Calendar & LMS Sync:** Import deadlines directly from Google Classroom, Canvas, or Moodle via ICS/REST APIs.
- **Pomodoro Focus Timer:** Built-in live countdown timer feeding exact actual study minutes directly into `Performance_Records`.
- **Personalized ML Re-Training:** Periodically fit per-student completion probability models across time-of-day windows to discover peak cognitive hours automatically.
- **Spaced Repetition Engine:** Auto-schedule SM-2 / spaced-recall revision intervals leading up to exam dates.

---

## 18. Conclusion

**STUDYGENIUS AI** demonstrates how combining object-oriented software architecture, relational persistence, hybrid rule-based and Scikit-learn machine learning, and closed-loop adaptive scheduling transforms student task management from a passive checklist into an intelligent, explainable academic companion. All core modules, database tables, automated tests, and interactive visualizations are verified and ready for academic demonstration and GitHub submission.

---

## 19. References

1. Russell, S., & Norvig, P. (2020). *Artificial Intelligence: A Modern Approach* (4th ed.). Pearson. (Rational agent architectures & utility-based decision making).
2. Pedregosa, F., et al. (2011). *Scikit-learn: Machine Learning in Python*. Journal of Machine Learning Research, 12, 2825–2830.
3. Streamlit Documentation. *Streamlit App Testing & Session Architecture*. https://docs.streamlit.io
4. SQLAlchemy Documentation. *SQLAlchemy 2.0 ORM & SQLite Persistence*. https://docs.sqlalchemy.org
5. Plotly Python Open Source Graphing Library. https://plotly.com/python/

