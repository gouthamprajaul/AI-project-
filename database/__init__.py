"""Database package for STUDYGENIUS AI."""

from database.db import DatabaseManager, get_db_manager, init_database
from database.models import (
    AgentDecision,
    AgentMemory,
    Base,
    PerformanceRecord,
    Student,
    StudySchedule,
    Subject,
    Task,
    TaskHistory,
)

__all__ = [
    "Base",
    "Student",
    "Subject",
    "Task",
    "StudySchedule",
    "TaskHistory",
    "AgentMemory",
    "AgentDecision",
    "PerformanceRecord",
    "DatabaseManager",
    "get_db_manager",
    "init_database",
]

