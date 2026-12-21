"""
Move / swap logic for the Edit Rota page.

No database access here, so the rules can be tested on their own.
The page works out a plan with plan_move() or plan_assign(), shows it to the
admin, and only writes plan["changes"] to the database once they confirm.

Terms
-----
amap     : {(consultant_id, date): shift_code} for the current draft
source   : the doctor, shift and date(s) the admin selected
target   : the shift and date(s) the admin wants that doctor moved to
A move is a swap: whoever was on the target takes the source shift and dates.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from utils.shift_calendar import build_units, shift_applies_on


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def span_text(dates: list[date]) -> str:
    """'Mon 07 Dec' or 'Mon 07 Dec to Sun 13 Dec'."""
    dates = sorted(dates)
    first, last = dates[0], dates[-1]
    if first == last:
        return first.strftime("%a %d %b")
    return f"{first.strftime('%a %d %b')} to {last.strftime('%a %d %b')}"


def unit_containing(shift: dict, d: date, days: list[date]) -> list[date]:
    """The single day, or the whole block, of `shift` that includes date d."""
    for unit in build_units(shift, days):
        if d in unit:
            return unit
    return [d]


def occupant(amap: dict, d: date, code: str) -> Optional[str]:
    """The consultant on shift `code` on date d, or None if it is empty."""
    for (cid, x), c in amap.items():
        if x == d and c == code:
            return cid
    return None


def source_block(amap: dict, cid: str, code: str, d: date, shift: dict, days: list[date]) -> list[date]:
    """Dates in the block around d that this doctor actually holds for this shift."""
    unit = unit_containing(shift, d, days) if shift.get("is_block") else [d]
    return [x for x in unit if amap.get((cid, x)) == code]


def target_block(shift: dict, d: date, days: list[date]) -> list[date]:
    return unit_containing(shift, d, days) if shift.get("is_block") else [d]


# ---------------------------------------------------------------------------
# Warnings shared by both plans
# ---------------------------------------------------------------------------

def _soft_checks(
    new_map: dict,
    placements: list[tuple[str, date, str]],
    names: dict,
    leave_lookup: dict,
    no_weekends: set,
    rules: list[dict],
) -> list[str]:
    """Leave, no-weekends and sequence-rule warnings for the new placements."""
    warnings: list[str] = []
    for cid, d, code in placements:
        who = names.get(cid, "?")
        if d.isoformat() in leave_lookup.get(cid, set()):
            warnings.append(f"{who} is on leave on {d.strftime('%a %d %b')}.")
        if cid in no_weekends and d.weekday() >= 5:
            warnings.append(f"{who} is marked 'no weekends' but would work {d.strftime('%a %d %b')}.")
        for rule in rules:
            pre, fol = rule.get("preceding_shift_code"), rule.get("following_shift_code")
            if not (pre and fol):
                continue
            prev_code = new_map.get((cid, d - timedelta(days=1)))
            next_code = new_map.get((cid, d + timedelta(days=1)))
            if (prev_code == pre and code == fol) or (code == pre and next_code == fol):
                level = {3: "absolute", 2: "mildly hard", 1: "soft"}[rule["hardness"]]
                warnings.append(
                    f"{who} on {d.strftime('%a %d %b')}: breaks the {level} rule '{rule['description']}'."
                )
    # Remove duplicates while keeping order
    return list(dict.fromkeys(warnings))


def _changes(amap: dict, new_map: dict, touched: set) -> list[dict]:
    return [
        {"consultant_id": cid, "date": d, "shift_code": new_map.get((cid, d))}
        for (cid, d) in sorted(touched, key=lambda k: (k[1], k[0]))
        if new_map.get((cid, d)) != amap.get((cid, d))
    ]


# ---------------------------------------------------------------------------
# Move (swap) a doctor to another shift / date
# ---------------------------------------------------------------------------

def plan_move(
    amap: dict,
    cid: str,
    src_code: str,
    src_dates: list[date],
    tgt_code: str,
    tgt_dates: list[date],
    shifts: list[dict],
    names: dict,
    leave_lookup: dict,
    no_weekends: set,
    rules: list[dict],
) -> dict:
    """
    Move doctor `cid` from src_code on src_dates to tgt_code on tgt_dates.
    Whoever holds the target slot takes the source slot. Dates are paired
    in order (first source day with first target day, and so on).

    Returns {"changes", "summary", "errors", "warnings"}.
    Changes must not be applied if "errors" is not empty.
    """
    src_dates, tgt_dates = sorted(src_dates), sorted(tgt_dates)
    shift_map = {s["code"]: s for s in shifts}
    errors: list[str] = []

    if len(src_dates) != len(tgt_dates):
        errors.append(
            f"The target block covers {len(tgt_dates)} day(s) in this rota but the block "
            f"being moved covers {len(src_dates)}. Choose a block of the same length, or move a single day."
        )
        return {"changes": [], "summary": [], "errors": errors, "warnings": []}

    if src_code == tgt_code and src_dates == tgt_dates:
        errors.append("That is where this doctor already is. Choose a different date or shift.")
        return {"changes": [], "summary": [], "errors": errors, "warnings": []}

    not_running = [td for td in tgt_dates if not shift_applies_on(shift_map[tgt_code], td)]
    if not_running:
        errors.append(f"Shift {tgt_code} does not run on {span_text(not_running)}.")

    src_set, tgt_set = set(src_dates), set(tgt_dates)
    pairs = list(zip(src_dates, tgt_dates))
    others = {td: occupant(amap, td, tgt_code) for td in tgt_dates}

    # Collect clashes grouped by (doctor, shift) so a block clash is one line, not seven
    mover_busy: dict[str, list[date]] = {}
    other_busy: dict[tuple[str, str], list[date]] = {}
    for sd, td in pairs:
        # The moving doctor must be free on the target day (or only be vacating the source shift there)
        mine = amap.get((cid, td))
        if mine and not (td in src_set and mine == src_code):
            mover_busy.setdefault(mine, []).append(td)
        # The doctor being swapped in must be free on the source day
        other = others[td]
        if other and other != cid:
            theirs = amap.get((other, sd))
            if theirs and not (sd in tgt_set and theirs == tgt_code):
                other_busy.setdefault((other, theirs), []).append(sd)
    for code, ds in mover_busy.items():
        errors.append(f"{names.get(cid, '?')} is already working shift {code} on {span_text(ds)}.")
    for (other, code), ds in other_busy.items():
        errors.append(
            f"{names.get(other, '?')} would take shift {src_code} on {span_text(ds)}, "
            f"but is already working shift {code} then."
        )

    if errors:
        return {"changes": [], "summary": [], "errors": list(dict.fromkeys(errors)), "warnings": []}

    # Build the new map: clear both sides first, then place, so same-day swaps work
    new_map = dict(amap)
    touched: set = set()
    for sd, td in pairs:
        new_map[(cid, sd)] = None
        touched.add((cid, sd))
        other = others[td]
        if other and other != cid:
            new_map[(other, td)] = None
            touched.add((other, td))
    placements: list[tuple[str, date, str]] = []
    for sd, td in pairs:
        new_map[(cid, td)] = tgt_code
        touched.add((cid, td))
        placements.append((cid, td, tgt_code))
        other = others[td]
        if other and other != cid:
            new_map[(other, sd)] = src_code
            touched.add((other, sd))
            placements.append((other, sd, src_code))

    # Plain-English summary
    summary = [
        f"{names.get(cid, '?')}: {src_code} on {span_text(src_dates)} → {tgt_code} on {span_text(tgt_dates)}"
    ]
    by_other: dict[str, list[tuple[date, date]]] = {}
    empty_src: list[date] = []
    for sd, td in pairs:
        other = others[td]
        if other and other != cid:
            by_other.setdefault(other, []).append((sd, td))
        else:
            empty_src.append(sd)
    for other, ps in by_other.items():
        summary.append(
            f"{names.get(other, '?')}: {tgt_code} on {span_text([p[1] for p in ps])} → "
            f"{src_code} on {span_text([p[0] for p in ps])}"
        )

    warnings = _soft_checks(new_map, placements, names, leave_lookup, no_weekends, rules)
    if empty_src:
        warnings.insert(
            0,
            f"Nobody is on {tgt_code} on {span_text([td for sd, td in pairs if sd in empty_src])}, "
            f"so {src_code} on {span_text(empty_src)} will be left uncovered.",
        )

    return {
        "changes": _changes(amap, new_map, touched),
        "summary": summary,
        "errors": [],
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Remove a doctor from a shift
# ---------------------------------------------------------------------------

def plan_remove(amap: dict, cid: str, code: str, dates: list[date], names: dict) -> dict:
    """Take doctor `cid` off shift `code` on the given dates, leaving the shift empty."""
    dates = sorted(d for d in dates if amap.get((cid, d)) == code)
    if not dates:
        return {"changes": [], "summary": [], "errors": [f"{names.get(cid, '?')} is not on {code} on those dates."], "warnings": []}
    return {
        "changes": [{"consultant_id": cid, "date": d, "shift_code": None} for d in dates],
        "summary": [f"{names.get(cid, '?')}: removed from {code} on {span_text(dates)}"],
        "errors": [],
        "warnings": [f"{code} on {span_text(dates)} will be left uncovered."],
    }


# ---------------------------------------------------------------------------
# Fill an empty shift
# ---------------------------------------------------------------------------

def plan_assign(
    amap: dict,
    cid: str,
    code: str,
    dates: list[date],
    names: dict,
    leave_lookup: dict,
    no_weekends: set,
    rules: list[dict],
) -> dict:
    """Put doctor `cid` on an empty shift for the given dates."""
    errors: list[str] = []
    covered: dict[str, list[date]] = {}
    busy: dict[str, list[date]] = {}
    for d in dates:
        holder = occupant(amap, d, code)
        if holder:
            covered.setdefault(holder, []).append(d)
        mine = amap.get((cid, d))
        if mine:
            busy.setdefault(mine, []).append(d)
    for holder, ds in covered.items():
        errors.append(f"Shift {code} on {span_text(ds)} is already covered by {names.get(holder, '?')}.")
    for mine, ds in busy.items():
        errors.append(f"{names.get(cid, '?')} is already working shift {mine} on {span_text(ds)}.")
    if errors:
        return {"changes": [], "summary": [], "errors": list(dict.fromkeys(errors)), "warnings": []}

    new_map = dict(amap)
    for d in dates:
        new_map[(cid, d)] = code
    placements = [(cid, d, code) for d in dates]
    return {
        "changes": _changes(amap, new_map, {(cid, d) for d in dates}),
        "summary": [f"{names.get(cid, '?')}: covers {code} on {span_text(dates)}"],
        "errors": [],
        "warnings": _soft_checks(new_map, placements, names, leave_lookup, no_weekends, rules),
    }
