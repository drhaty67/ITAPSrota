"""
Shared shift-calendar logic.

Used by the generator, the on-screen grid, the edit page and the Excel export
so they all agree on which shift runs on which date.

Single shift : runs on weekdays (Mon-Fri) or weekends (Sat-Sun), per is_weekend.
Block shift  : runs on the days covered by a block that starts on block_start_day
               and lasts block_days days. One doctor covers the whole block.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta


def _block_len(shift: dict) -> int:
    return max(1, int(shift.get("block_days") or 1))


def block_offset(shift: dict, d: date) -> int:
    """Days since the most recent block start day (0 = first day of a block)."""
    return (d.weekday() - int(shift.get("block_start_day") or 0)) % 7


def shift_applies_on(shift: dict, d: date) -> bool:
    """True if this shift can be worked on date d."""
    if shift.get("is_block"):
        return block_offset(shift, d) < _block_len(shift)
    return bool(shift.get("is_weekend")) == (d.weekday() >= 5)


def build_units(shift: dict, days: list[date]) -> list[list[date]]:
    """
    Split the rota period into coverable units for one shift.
    Single shift -> one unit per applicable day.
    Block shift  -> one unit per block (partial blocks at the period edges are
                    trimmed to the period).
    Each unit needs exactly one doctor.
    """
    in_period = set(days)
    covered: set[date] = set()
    units: list[list[date]] = []
    for d in days:
        if d in covered or not shift_applies_on(shift, d):
            continue
        if shift.get("is_block"):
            anchor = d - timedelta(days=block_offset(shift, d))
            dates = [anchor + timedelta(days=i) for i in range(_block_len(shift))]
            dates = [x for x in dates if x in in_period]
        else:
            dates = [d]
        covered.update(dates)
        units.append(dates)
    return units


def expected_block_end_day(start_day: int, block_days: int) -> int:
    """Weekday index (0=Mon) on which a block starting on start_day ends."""
    return (start_day + block_days - 1) % 7


def count_shifts(assignments: list[dict], shifts: list[dict]) -> dict[tuple, int]:
    """
    Count shifts per (consultant_id, shift_code).
    A block counts once, not once per day.
    """
    shift_map = {s["code"]: s for s in shifts}
    by_day = {
        (a["consultant_id"], a["assignment_date"]): a.get("shift_code")
        for a in assignments
    }
    counts: dict[tuple, int] = defaultdict(int)
    for (cid, ds), code in by_day.items():
        if not code:
            continue
        shift = shift_map.get(code)
        if shift and shift.get("is_block"):
            d = date.fromisoformat(ds)
            prev = by_day.get((cid, (d - timedelta(days=1)).isoformat()))
            if prev == code and block_offset(shift, d) != 0:
                continue  # continuation of a block already counted
        counts[(cid, code)] += 1
    return counts
