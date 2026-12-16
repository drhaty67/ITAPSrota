"""Date utility helpers."""
from datetime import date, timedelta


def date_range(start: date, end: date) -> list[date]:
    """Return a list of dates from start to end inclusive."""
    days = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)
    return days


def is_weekend(d: date) -> bool:
    return d.weekday() >= 5


def weekdays_in_range(start: date, end: date) -> list[date]:
    return [d for d in date_range(start, end) if not is_weekend(d)]


def weekends_in_range(start: date, end: date) -> list[date]:
    return [d for d in date_range(start, end) if is_weekend(d)]
