"""Streamlit UI modules for STUDYGENIUS AI."""

from modules.activity_log import render_activity_log
from modules.analytics import render_analytics
from modules.dashboard import render_dashboard
from modules.profile import render_profile
from modules.study_assistant import render_study_assistant
from modules.study_planner_view import render_study_planner
from modules.task_manager import render_task_manager

__all__ = [
    "render_dashboard",
    "render_profile",
    "render_task_manager",
    "render_study_planner",
    "render_study_assistant",
    "render_analytics",
    "render_activity_log",
]

