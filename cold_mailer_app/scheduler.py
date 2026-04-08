"""
Scheduler module for coldmailer.
Determines whether it is safe to send follow-ups based on working hours,
working days, and Indian public holidays.
Initial cold emails have no time restrictions.
"""

from datetime import datetime, timedelta
from typing import List, Tuple
import pytz
from config import (
    WORKING_HOUR_START,
    WORKING_HOUR_END,
    TIMEZONE,
)

# Indian public holidays 2025-2026
# Format: (month, day)
INDIAN_HOLIDAYS: List[Tuple[int, int]] = [
    # 2025
    (1, 26),   # Republic Day
    (3, 14),   # Maha Shivaratri
    (3, 31),   # Diwali (Dussehra)
    (4, 10),   # Eid ul-Fitr
    (4, 14),   # Dr. Ambedkar Jayanti
    (4, 18),   # Good Friday
    (5, 12),   # Buddha Purnima
    (6, 7),    # Eid ul-Adha
    (8, 15),   # Independence Day
    (10, 2),   # Gandhi Jayanti
    (10, 20),  # Dussehra
    (10, 23),  # Diwali
    (11, 5),   # Diwali (Govardhan Puja)
    (12, 25),  # Christmas
    # 2026
    (1, 26),   # Republic Day
    (3, 20),   # Holi
    (4, 2),    # Good Friday
    (4, 3),    # Eid ul-Fitr
    (4, 14),   # Dr. Ambedkar Jayanti
    (4, 15),   # Eid ul-Adha
    (5, 1),    # May Day
    (7, 16),   # Muharram (approx)
    (8, 15),   # Independence Day
    (10, 2),   # Gandhi Jayanti
    (10, 19),  # Dussehra
    (11, 14),  # Diwali
    (12, 25),  # Christmas
]


def get_tz() -> pytz.timezone:
    """Get timezone object for configured timezone."""
    return pytz.timezone(TIMEZONE)


def is_holiday(dt: datetime) -> bool:
    """
    Check if a date is an Indian public holiday.

    Args:
        dt: datetime object (timezone-aware)

    Returns:
        True if date is a holiday
    """
    month = dt.month
    day = dt.day
    return (month, day) in INDIAN_HOLIDAYS


def is_weekend(dt: datetime) -> bool:
    """
    Check if a date is Saturday or Sunday.

    Args:
        dt: datetime object

    Returns:
        True if date is weekend
    """
    return dt.weekday() >= 5  # 5=Saturday, 6=Sunday


def is_working_time() -> bool:
    """
    Check if current time is during working hours on a working day.
    Working day: Monday-Friday, not a holiday.
    Working hours: WORKING_HOUR_START to WORKING_HOUR_END IST.

    Returns:
        True if it is safe to send a follow-up now
    """
    tz = get_tz()
    now = datetime.now(tz)

    # Check if weekend or holiday
    if is_weekend(now) or is_holiday(now):
        return False

    # Check if within working hours
    current_hour = now.hour
    if current_hour < WORKING_HOUR_START or current_hour >= WORKING_HOUR_END:
        return False

    return True


def next_working_datetime() -> datetime:
    """
    Calculate the next valid datetime to send a follow-up.
    If today is a weekend or holiday, skip to next working day.
    If current time is outside working hours, return next working day at start hour.

    Returns:
        datetime object in configured timezone representing next valid send time
    """
    tz = get_tz()
    now = datetime.now(tz)

    # Start with tomorrow at working hour start
    candidate = now.replace(hour=WORKING_HOUR_START, minute=0, second=0, microsecond=0)

    # If still within working hours today, return today at next working time
    if (
        now.hour < WORKING_HOUR_START
        and not (is_weekend(now) or is_holiday(now))
    ):
        return candidate

    # Move to next day
    candidate = candidate + timedelta(days=1)

    # Skip weekends and holidays
    while is_weekend(candidate) or is_holiday(candidate):
        candidate = candidate + timedelta(days=1)

    return candidate


def should_send_followup() -> bool:
    """
    Check if it is safe to send a follow-up email right now.
    Returns False if outside working hours or on a holiday/weekend.

    Returns:
        True if a follow-up can be sent immediately
    """
    return is_working_time()


def get_next_send_time() -> str:
    """
    Get human-readable next send time.

    Returns:
        Formatted string like "2026-03-15 09:00 IST"
    """
    next_dt = next_working_datetime()
    return next_dt.strftime("%Y-%m-%d %H:%M %Z")
