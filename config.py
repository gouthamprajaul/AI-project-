"""Central configuration and domain constants for STUDYGENIUS AI."""

from pathlib import Path

APP_NAME = "STUDYGENIUS AI"
TAGLINE = "Your Intelligent Academic Companion"
VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "studygenius.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"
ASSETS_DIR = BASE_DIR / "assets"
REPORTS_DIR = BASE_DIR / "reports"
SCREENSHOTS_DIR = BASE_DIR / "screenshots"

DIFFICULTY_LEVELS = ["Easy", "Medium", "Hard"]
DIFFICULTY_WEIGHTS = {
    "Easy": 1.0,
    "Medium": 1.6,
    "Hard": 2.3,
}

TASK_TYPES = ["Assignment", "Exam", "Revision", "Project"]
TASK_TYPE_WEIGHTS = {
    "Exam": 1.45,
    "Project": 1.25,
    "Assignment": 1.15,
    "Revision": 1.0,
}

TASK_STATUSES = ["Pending", "In Progress", "Completed", "Missed"]

TIME_PREFERENCES = [
    "Morning (06:00-12:00)",
    "Afternoon (12:00-17:00)",
    "Evening (17:00-22:00)",
    "Night (22:00-02:00)",
    "Flexible",
]

# Ordered study windows (start_hour, end_hour) in 24h format
PREFERRED_TIME_WINDOWS = {
    "Morning (06:00-12:00)": [(7, 12), (14, 18), (19, 22)],
    "Afternoon (12:00-17:00)": [(13, 17), (18, 21), (8, 12)],
    "Evening (17:00-22:00)": [(17, 22), (9, 12), (14, 17)],
    "Night (22:00-02:00)": [(20, 24), (16, 20), (10, 13)],
    "Flexible": [(9, 12), (14, 18), (19, 22)],
}

PRIORITY_FACTOR_WEIGHTS = {
    "deadline_urgency": 0.34,
    "task_difficulty": 0.16,
    "estimated_time": 0.12,
    "subject_importance": 0.16,
    "pending_workload": 0.10,
    "student_performance_gap": 0.12,
}

DEFAULT_BREAK_MINUTES = 15
MAX_CONTINUOUS_STUDY_MINUTES = 90
MIN_SESSION_MINUTES = 30
ADAPTIVE_FAILURE_THRESHOLD = 2

SUBJECT_COLORS = [
    "#6366F1",
    "#22D3EE",
    "#10B981",
    "#F59E0B",
    "#EC4899",
    "#8B5CF6",
    "#14B8A6",
    "#F97316",
]

THEME = {
    "bg_canvas": "#0B1120",
    "bg_surface": "#111827",
    "bg_elevated": "#1E293B",
    "border_subtle": "#283548",
    "text_primary": "#F8FAFC",
    "text_secondary": "#94A3B8",
    "primary": "#6366F1",
    "accent": "#22D3EE",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
}

