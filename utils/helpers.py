"""Validation, formatting, and safe HTML utilities for STUDYGENIUS AI."""

import html
from datetime import date, datetime, time
from typing import Optional, Tuple


def safe_escape(text: Optional[str]) -> str:
    """Escape text before embedding inside custom HTML cards."""
    if text is None:
        return ""
    return html.escape(str(text), quote=True)


def validate_non_empty(value: Optional[str], field_name: str, min_len: int = 2) -> Tuple[bool, str]:
    """Validate that a required string input is non-empty and meets minimum length."""
    cleaned = (value or "").strip()
    if not cleaned:
        return False, f"{field_name} cannot be empty."
    if len(cleaned) < min_len:
        return False, f"{field_name} must be at least {min_len} characters long."
    return True, cleaned


def validate_positive_float(
    value: float, field_name: str, min_val: float = 0.25, max_val: float = 100.0
) -> Tuple[bool, str]:
    """Validate numeric bounds for hours or scores."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return False, f"{field_name} must be a valid number."
    if num < min_val or num > max_val:
        return False, f"{field_name} must be between {min_val} and {max_val}."
    return True, ""


def validate_deadline(
    deadline_date: Optional[date],
    deadline_time: Optional[time] = None,
    allow_past: bool = False,
) -> Tuple[bool, Optional[datetime], str]:
    """Validate and combine date + time into a deadline datetime."""
    if deadline_date is None:
        return False, None, "Please select a valid deadline date."
    t = deadline_time or time(23, 59)
    try:
        dt = datetime.combine(deadline_date, t)
    except Exception as exc:
        return False, None, f"Invalid date/time combination: {exc}"
    if not allow_past and dt < datetime.now():
        return False, None, "Deadline cannot be in the past. Choose an upcoming date/time."
    return True, dt, ""


def format_hours(hours: float) -> str:
    """Render decimal hours in a human-readable format (e.g., '2.5 hrs' or '45 mins')."""
    if hours <= 0:
        return "0 mins"
    if hours < 1.0:
        mins = round(hours * 60)
        return f"{mins} mins"
    return f"{hours:.1f} hrs"


def format_countdown(deadline: datetime, reference: Optional[datetime] = None) -> str:
    """Format remaining time until deadline clearly."""
    now = reference or datetime.now()
    delta = deadline - now
    total_hours = delta.total_seconds() / 3600.0
    if total_hours < 0:
        overdue_hrs = abs(total_hours)
        if overdue_hrs < 24:
            return f"Overdue by {overdue_hrs:.1f}h"
        return f"Overdue by {int(overdue_hrs // 24)}d"
    if total_hours < 24:
        return f"{max(1, int(round(total_hours)))}h left"
    days = int(total_hours // 24)
    rem_hours = int(round(total_hours % 24))
    if days == 1:
        return f"1d {rem_hours}h left"
    return f"{days}d {rem_hours}h left"


def priority_label_from_score(score: float) -> str:
    """Map numeric priority score (0-100) to categorical priority tier."""
    if score >= 80:
        return "Critical"
    if score >= 62:
        return "High"
    if score >= 40:
        return "Medium"
    return "Low"

