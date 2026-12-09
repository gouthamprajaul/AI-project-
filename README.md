# STUDYGENIUS AI — Intelligent Student Productivity Agent

> **Your Intelligent Academic Companion**

**STUDYGENIUS AI** is an autonomous, software-based Intelligent AI Agent built with Python, Streamlit, Scikit-learn, SQLAlchemy, SQLite, and Plotly. Unlike static to-do dashboards or generic chatbots, STUDYGENIUS AI implements a complete closed-loop agent architecture (**Perception → State Management → Reasoning → Planning → Action → Feedback → Memory**) that observes a student's live academic workload, computes explainable task priorities, generates conflict-free daily and weekly study timetables, learns from missed sessions, breaks down overwhelming work, and answers student questions using real persisted data.

---

## Key Features

1. **Academic Productivity Dashboard (`modules/dashboard.py`)**
   - Displays total, completed, and pending tasks, completion percentage, weekly studied hours, upcoming deadlines, today's interactive study blocks, and an **AI Agent Next Best Action** explanation banner.
2. **Student Profile & Subject Management (`modules/profile.py`)**
   - Persistent configuration of student name, academic goals, target GPA, daily study hours, preferred study time windows, learning pace, and per-subject difficulty, importance, and current score.
   - One-click **Load / Reset Sample Data** or **Clear All Data** to start with custom coursework.
3. **Intelligent Task Manager (`modules/task_manager.py`)**
   - Full CRUD (Add, Edit, Delete, Mark Completed, Log Missed, Reopen) with deadline validation, duplicate checks, and live priority recalculation.
4. **AI Decision-Making Engine (`agent/priority_engine.py`, `agent/decision_engine.py`)**
   - Combines a **6-factor weighted academic decision matrix** (deadline urgency, task difficulty, time pressure, subject importance, pending workload, and student performance gap) with a **Scikit-learn `RandomForestRegressor`** calibrated on student history.
   - Explains *why* every task received its priority score (`0–100`) and *why* the top task was chosen.
5. **Intelligent Study Planner (`agent/study_planner.py`)**
   - Generates conflict-free, non-overlapping daily and weekly timetables aligned to preferred study windows, daily hour budgets, adaptive continuous-block caps, and 15-minute cognitive breaks.
6. **Adaptive AI Agent (`agent/adaptive_engine.py`)**
   - Detects overdue scheduled slots and repeatedly missed difficult tasks, shortens unrealistic study block durations in long-term `Agent_Memory`, decomposes oversized struggling tasks into smaller manageable micro-sessions, and recalculates the remaining timetable.
7. **AI Study Assistant (`modules/study_assistant.py`)**
   - Works **100% offline** using a Scikit-learn TF-IDF intent matcher + rule-based synthesis grounded in live SQLite records.
   - Optionally enhances natural-language responses via any OpenAI-compatible API endpoint when an API key is supplied, with automatic fallback to the offline engine.
8. **Performance Analytics (`modules/analytics.py`)**
   - Interactive Plotly visualizations for planned vs. actual daily hours, pending vs. completed ratios, subject-wise scores, and weekly productivity trends.
9. **Agent Activity Log & Memory Inspector (`modules/activity_log.py`)**
   - Auditable record of every agent cycle, tool invocation, selected task, priority score, reasoning trace, schedule change, and learned long-term memory pattern.

---

## Requirements

- Python 3.10+ (tested on Python 3.13.7)
- Packages listed in `requirements.txt`:
  - `streamlit>=1.38.0`
  - `plotly>=5.22.0`
  - `pandas>=2.2.0`
  - `numpy>=1.26.0`
  - `scikit-learn>=1.5.0`
  - `sqlalchemy>=2.0.30`
  - `requests>=2.32.0`
  - `pytest>=8.0.0`

---

## Installation & How to Run

1. **Clone or open the project folder:**
   ```bash
   cd studygenius-ai
   ```

2. **(Recommended) Create and activate a virtual environment:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # On Windows: .venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Launch the application:**
   ```bash
   streamlit run app.py
   ```
   On first launch, STUDYGENIUS AI automatically initializes `studygenius.db`, seeds realistic sample data (5 subjects, 10 tasks, and 7 days of study history), and executes an initial AI agent planning cycle.

5. **Run automated tests:**
   ```bash
   python -m pytest -v
   ```

### Optional LLM Integration
The AI Study Assistant operates fully offline by default. To enable optional LLM response polishing, expand **Optional LLM Enhancement Settings** inside the **AI Study Assistant** page and provide an OpenAI-compatible API key (or export `OPENAI_API_KEY` in your environment).

---

## Project Structure

```text
studygenius-ai/
├── app.py                        # Streamlit entry point & sidebar navigation
├── config.py                     # Domain constants, weights, and theme tokens
├── requirements.txt              # Python dependencies
├── README.md                     # Setup & project overview
├── .streamlit/
│   └── config.toml               # Dark theme Streamlit configuration
├── agent/
│   ├── __init__.py
│   ├── intelligent_agent.py      # 7-stage agent loop & Study Assistant orchestrator
│   ├── decision_engine.py        # Autonomous tool selector & decision logger
│   ├── priority_engine.py        # Hybrid rule-based + Scikit-learn priority scorer
│   ├── study_planner.py          # Non-overlapping daily/weekly timetable generator
│   ├── adaptive_engine.py        # Missed-task detection, task splitting & adaptation
│   └── agent_memory.py           # Persistent Agent_Memory & Agent_Decisions manager
├── database/
│   ├── __init__.py
│   ├── db.py                     # SQLAlchemy engine & transactional session manager
│   └── models.py                 # 8 SQLite ORM models with relational foreign keys
├── modules/
│   ├── __init__.py
│   ├── ui_components.py          # Reusable KPI cards, badges, and Plotly dark layout
│   ├── dashboard.py              # Module 1: Dashboard
│   ├── profile.py                # Module 2: Student Profile & Sample Data controls
│   ├── task_manager.py           # Module 3: Intelligent Task Manager
│   ├── study_planner_view.py     # Modules 4, 5, 6: Decision Engine, Planner & Adaptive AI
│   ├── study_assistant.py        # Module 7: AI Study Assistant
│   ├── analytics.py              # Module 8: Performance Analytics
│   └── activity_log.py           # Module 9: Agent Activity Log
├── utils/
│   ├── __init__.py
│   ├── helpers.py                # Input validation, date checks, HTML escaping
│   └── sample_data.py            # 5 subjects, 10 tasks & 7-day sample seed/reset
├── assets/
│   └── style.css                 # Custom dark-mode CSS design system
├── tests/
│   ├── test_agent_workflow.py    # End-to-end tests for all 9 agent scenarios
│   └── test_streamlit_ui.py      # Streamlit AppTest UI verification across all pages
├── reports/
│   └── project_report.md         # Full 19-section academic project report
└── screenshots/                  # Rendered application screenshots
```

---

## Screenshots

| Dashboard | AI Decision Engine |
| --- | --- |
| ![Dashboard](screenshots/01_dashboard.png) | ![Decision Engine](screenshots/02_decision_planner.png) |

| Weekly Timetable | Intelligent Task Manager |
| --- | --- |
| ![Weekly Timetable](screenshots/08_weekly_timetable.png) | ![Task Manager](screenshots/03_task_manager.png) |

| AI Study Assistant | Performance Analytics |
| --- | --- |
| ![AI Study Assistant](screenshots/04_study_assistant.png) | ![Performance Analytics](screenshots/05_analytics.png) |

| Agent Activity Log | Student Profile |
| --- | --- |
| ![Agent Activity Log](screenshots/06_activity_log.png) | ![Student Profile](screenshots/07_student_profile.png) |

---

## GitHub Setup Instructions

```bash
git init
git add .
git commit -m "Initial commit: STUDYGENIUS AI Intelligent Student Productivity Agent"
git branch -M main
git remote add origin https://github.com/<your-username>/studygenius-ai.git
git push -u origin main
```

> Add `.venv/`, `__pycache__/`, `.pytest_cache/`, and `studygenius.db` to `.gitignore` if you do not want local runtime databases or virtual environments pushed to GitHub.

