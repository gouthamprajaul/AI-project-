"""SQLAlchemy ORM models for STUDYGENIUS AI."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base declarative class for all SQLite tables."""


class Student(Base):
    """Stores student academic profile and study preferences."""

    __tablename__ = "Students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    academic_goal: Mapped[str] = mapped_column(Text, nullable=False, default="Achieve academic excellence")
    target_gpa: Mapped[float] = mapped_column(Float, nullable=False, default=9.0)
    daily_study_hours: Mapped[float] = mapped_column(Float, nullable=False, default=4.0)
    preferred_study_time: Mapped[str] = mapped_column(
        String(64), nullable=False, default="Evening (17:00-22:00)"
    )
    learning_pace: Mapped[str] = mapped_column(String(32), nullable=False, default="Balanced")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )

    subjects: Mapped[list["Subject"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    schedules: Mapped[list["StudySchedule"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    task_history: Mapped[list["TaskHistory"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    memories: Mapped[list["AgentMemory"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    decisions: Mapped[list["AgentDecision"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    performance_records: Mapped[list["PerformanceRecord"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class Subject(Base):
    """Academic subjects tracked by the student."""

    __tablename__ = "Subjects"
    __table_args__ = (UniqueConstraint("student_id", "name", name="uq_student_subject_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("Students.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    difficulty_level: Mapped[str] = mapped_column(String(16), nullable=False, default="Medium")
    importance_weight: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    target_grade: Mapped[str] = mapped_column(String(16), nullable=False, default="A")
    current_score: Mapped[float] = mapped_column(Float, nullable=False, default=75.0)
    color_hex: Mapped[str] = mapped_column(String(16), nullable=False, default="#6366F1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    student: Mapped["Student"] = relationship(back_populates="subjects")
    tasks: Mapped[list["Task"]] = relationship(back_populates="subject", cascade="all, delete-orphan")
    performance_records: Mapped[list["PerformanceRecord"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )


class Task(Base):
    """Academic assignments, exams, revisions, and projects."""

    __tablename__ = "Tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("Students.id", ondelete="CASCADE"), nullable=False)
    subject_id: Mapped[int] = mapped_column(ForeignKey("Subjects.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    task_type: Mapped[str] = mapped_column(String(32), nullable=False, default="Assignment")
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="Medium")
    estimated_hours: Mapped[float] = mapped_column(Float, nullable=False, default=2.0)
    actual_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    deadline: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Pending")
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    priority_label: Mapped[str] = mapped_column(String(16), nullable=False, default="Medium")
    is_split_subtask: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    parent_task_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )

    student: Mapped["Student"] = relationship(back_populates="tasks")
    subject: Mapped["Subject"] = relationship(back_populates="tasks")
    schedules: Mapped[list["StudySchedule"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class StudySchedule(Base):
    """Generated daily and weekly timetable slots."""

    __tablename__ = "Study_Schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("Students.id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("Tasks.id", ondelete="CASCADE"), nullable=True
    )
    schedule_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[str] = mapped_column(String(8), nullable=False)
    end_time: Mapped[str] = mapped_column(String(8), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    slot_type: Mapped[str] = mapped_column(String(16), nullable=False, default="Study")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Scheduled")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    student: Mapped["Student"] = relationship(back_populates="schedules")
    task: Mapped[Optional["Task"]] = relationship(back_populates="schedules")


class TaskHistory(Base):
    """Immutable audit trail of task lifecycle events for adaptive learning."""

    __tablename__ = "Task_History"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("Students.id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("Tasks.id", ondelete="SET NULL"), nullable=True
    )
    task_title: Mapped[str] = mapped_column(String(200), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(120), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    planned_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    actual_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="Medium")
    outcome_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    student: Mapped["Student"] = relationship(back_populates="task_history")


class AgentMemory(Base):
    """Persistent long-term memory for learned student patterns and adaptations."""

    __tablename__ = "Agent_Memory"
    __table_args__ = (UniqueConstraint("student_id", "memory_key", name="uq_student_memory_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("Students.id", ondelete="CASCADE"), nullable=False)
    memory_type: Mapped[str] = mapped_column(String(48), nullable=False)
    memory_key: Mapped[str] = mapped_column(String(120), nullable=False)
    memory_value: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.75)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )

    student: Mapped["Student"] = relationship(back_populates="memories")


class AgentDecision(Base):
    """Explainable decision log generated by the intelligent agent."""

    __tablename__ = "Agent_Decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("Students.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_used: Mapped[str] = mapped_column(String(64), nullable=False)
    action_taken: Mapped[str] = mapped_column(String(160), nullable=False)
    selected_task_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("Tasks.id", ondelete="SET NULL"), nullable=True
    )
    selected_task_title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    priority_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    schedule_changes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    context_snapshot: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    student: Mapped["Student"] = relationship(back_populates="decisions")


class PerformanceRecord(Base):
    """Daily and subject-level academic productivity metrics."""

    __tablename__ = "Performance_Records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("Students.id", ondelete="CASCADE"), nullable=False)
    subject_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("Subjects.id", ondelete="SET NULL"), nullable=True
    )
    record_date: Mapped[date] = mapped_column(Date, nullable=False)
    planned_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    studied_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    tasks_completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tasks_missed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    productivity_score: Mapped[float] = mapped_column(Float, nullable=False, default=75.0)
    focus_rating: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    student: Mapped["Student"] = relationship(back_populates="performance_records")
    subject: Mapped[Optional["Subject"]] = relationship(back_populates="performance_records")

