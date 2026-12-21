"""
Rota generation algorithm.

Strategy:
  1. Pre-assign all fixed shifts (is_fixed=True).
  2. For each remaining day × consultant slot, run a greedy assignment
     with lookahead repair.
  3. Hardness-3 rules are hard constraints — a slot that would violate one
     is marked unavailable.
  4. Hardness-1 and -2 violations accrue a weighted penalty score.
  5. After greedy pass, run a local-search repair loop to swap pairs of
     assignments and reduce the penalty score.

Returns a list of assignment dicts ready for bulk_upsert_assignments().
"""

from __future__ import annotations

import random
from collections import defaultdict
from datetime import date, timedelta
from typing import Optional


# ---------------------------------------------------------------------------
# Penalty weights per hardness level
# ---------------------------------------------------------------------------
PENALTY_WEIGHT = {1: 1, 2: 5, 3: 10_000}  # hardness-3 is "infinite cost"


def _date_range(start: date, end: date) -> list[date]:
    days = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)
    return days


def _is_weekend(d: date) -> bool:
    return d.weekday() >= 5  # Saturday=5, Sunday=6


# ---------------------------------------------------------------------------
# Weekend/weekday shift compatibility
# ---------------------------------------------------------------------------

def _build_shift_day_type(shifts: list[dict]) -> dict[str, bool]:
    """Return {shift_code: is_weekend_shift} from shift definitions."""
    return {s["code"]: bool(s.get("is_weekend", False)) for s in shifts}


def _day_type_violation(
    d: date,
    proposed_code: Optional[str],
    shift_day_type: dict[str, bool],
) -> int:
    """
    Return a hardness-3 penalty if a weekend shift is proposed on a weekday
    or a weekday shift is proposed on a weekend.  Returns 0 if compatible.
    """
    if proposed_code is None:
        return 0
    shift_is_weekend = shift_day_type.get(proposed_code, False)
    day_is_weekend   = _is_weekend(d)
    if shift_is_weekend != day_is_weekend:
        return PENALTY_WEIGHT[3]
    return 0


# ---------------------------------------------------------------------------
# Violation checking
# ---------------------------------------------------------------------------

def _check_sequence_violation(
    assignment_map: dict[tuple, Optional[str]],
    consultant_id: str,
    check_date: date,
    proposed_code: Optional[str],
    rules: list[dict],
) -> int:
    """
    Return total penalty for assigning proposed_code to consultant on check_date.
    Checks the day before (preceding) and the day after (following).
    """
    penalty = 0
    prev_date = check_date - timedelta(days=1)
    prev_code = assignment_map.get((consultant_id, prev_date))
    next_date = check_date + timedelta(days=1)
    next_code = assignment_map.get((consultant_id, next_date))

    for rule in rules:
        pre = rule.get("preceding_shift_code")
        fol = rule.get("following_shift_code")
        hardness = rule["hardness"]
        w = PENALTY_WEIGHT[hardness]

        # Rule: after shift <pre>, must not do shift <fol>
        # Check: yesterday was <pre> and today would be <fol>
        if pre and fol:
            if prev_code == pre and proposed_code == fol:
                penalty += w
            # Also check: today is <pre> and tomorrow is already <fol>
            if proposed_code == pre and next_code == fol:
                penalty += w

    return penalty


def _no_weekend_penalty(d: date, proposed_code: Optional[str], no_weekends: bool) -> int:
    if no_weekends and proposed_code and _is_weekend(d):
        return PENALTY_WEIGHT[3]  # treat no-weekends as absolute
    return 0


# ---------------------------------------------------------------------------
# Target tracking
# ---------------------------------------------------------------------------

def _build_targets(consultants: list[dict], shifts: list[dict], shift_targets: list[dict]) -> dict[tuple, int]:
    """
    Return {(consultant_id, shift_code): target_count} adjusted for WTE.
    Uses per-consultant shift_targets rows; falls back to 0 if not set.
    """
    # Build lookup from shift_targets table: {(consultant_id, code): count}
    target_lookup = {
        (t["consultant_id"], t["shift_code"]): int(t.get("target_count", 0))
        for t in shift_targets
    }
    targets: dict[tuple, int] = {}
    for c in consultants:
        wte = float(c.get("wte", 1.0))
        for s in shifts:
            base = target_lookup.get((c["id"], s["code"]), 0)
            # WTE adjustment: scale linearly, minimum 0
            adjusted = max(0, round(base * min(wte, 1.0)))
            targets[(c["id"], s["code"])] = adjusted
    return targets


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def generate_rota(
    rota_period: dict,
    consultants: list[dict],
    shifts: list[dict],
    rules: list[dict],
    leave_entries: list[dict],
    fixed_shifts: list[dict],
    shift_targets: list[dict] | None = None,
) -> tuple[list[dict], int]:
    """
    Generate a rota for the given period.

    Returns
    -------
    assignments : list of dicts with keys rota_period_id, consultant_id,
                  assignment_date, shift_code, is_manual_edit
    penalty     : total soft-rule penalty score (0 = perfect)
    """
    period_id = rota_period["id"]
    start = date.fromisoformat(rota_period["start_date"])
    end = date.fromisoformat(rota_period["end_date"])
    days = _date_range(start, end)
    shift_codes = [s["code"] for s in shifts]

    # --- shift day-type lookup (enforced as hard constraint) ---
    shift_day_type = _build_shift_day_type(shifts)

    # --- leave lookup: {consultant_id: set of date strings on leave} ---
    leave_lookup: dict[str, set] = defaultdict(set)
    for le in leave_entries:
        leave_lookup[le["consultant_id"]].add(le["leave_date"])

    # --- no-weekends lookup ---
    no_weekends_set = {c["id"] for c in consultants if c.get("no_weekends")}

    # --- assignment map: {(consultant_id, date): shift_code | None} ---
    assignment_map: dict[tuple, Optional[str]] = {}
    for c in consultants:
        for d in days:
            assignment_map[(c["id"], d)] = None

    # --- pre-assign fixed shifts ---
    for fs in fixed_shifts:
        if fs["is_fixed"]:
            d = date.fromisoformat(fs["shift_date"])
            assignment_map[(fs["consultant_id"], d)] = fs["shift_code"]

    # --- targets ---
    targets = _build_targets(consultants, shifts, shift_targets or [])
    counts: dict[tuple, int] = defaultdict(int)
    # Count already-assigned fixed shifts toward targets
    for (cid, d), code in assignment_map.items():
        if code:
            counts[(cid, code)] += 1

    # --- greedy assignment ---
    # For each day, assign consultants who don't yet have a shift.
    # Shuffle consultants each day to avoid systematic bias.
    for d in days:
        cons_today = [c for c in consultants]
        random.shuffle(cons_today)
        for c in cons_today:
            cid = c["id"]
            if assignment_map[(cid, d)] is not None:
                continue  # already fixed
            if d.isoformat() in leave_lookup[cid]:
                continue  # on leave — leave as None

            # Score each shift option
            best_code: Optional[str] = None
            best_penalty = float("inf")

            candidates = list(shift_codes)
            random.shuffle(candidates)

            for code in candidates:
                # Hard reject: day-type mismatch (weekend shift on weekday or vice versa)
                dt_penalty = _day_type_violation(d, code, shift_day_type)
                if dt_penalty >= PENALTY_WEIGHT[3]:
                    continue

                # Hard reject: hardness-3 rule violations
                seq_penalty = _check_sequence_violation(
                    assignment_map, cid, d, code, rules
                )
                we_penalty = _no_weekend_penalty(d, code, cid in no_weekends_set)
                total = seq_penalty + we_penalty

                if total >= PENALTY_WEIGHT[3]:
                    continue  # skip — absolute rule violation

                # Prefer codes that still need more assignments
                remaining = targets.get((cid, code), 0) - counts.get((cid, code), 0)
                # Use remaining need as a tiebreaker (higher remaining = preferred)
                score = total - remaining * 0.01

                if score < best_penalty:
                    best_penalty = score
                    best_code = code

            if best_code is not None:
                assignment_map[(cid, d)] = best_code
                counts[(cid, best_code)] += 1

    # --- local search repair (reduce soft penalties) ---
    total_penalty = _compute_total_penalty(assignment_map, consultants, rules, no_weekends_set, shift_day_type)
    for _ in range(500):
        if total_penalty == 0:
            break
        improved = _try_swap(assignment_map, consultants, days, rules, no_weekends_set, leave_lookup, shift_day_type)
        if improved:
            total_penalty = _compute_total_penalty(assignment_map, consultants, rules, no_weekends_set, shift_day_type)

    # --- build output list ---
    assignments = []
    for (cid, d), code in assignment_map.items():
        assignments.append({
            "rota_period_id": period_id,
            "consultant_id": cid,
            "assignment_date": d.isoformat(),
            "shift_code": code,
            "is_manual_edit": False,
        })

    return assignments, total_penalty


def _compute_total_penalty(
    assignment_map: dict,
    consultants: list[dict],
    rules: list[dict],
    no_weekends_set: set,
    shift_day_type: dict[str, bool],
) -> int:
    total = 0
    for (cid, d), code in assignment_map.items():
        total += _check_sequence_violation(assignment_map, cid, d, code, rules)
        total += _no_weekend_penalty(d, code, cid in no_weekends_set)
        total += _day_type_violation(d, code, shift_day_type)
    return total


def _try_swap(
    assignment_map: dict,
    consultants: list[dict],
    days: list[date],
    rules: list[dict],
    no_weekends_set: set,
    leave_lookup: dict,
    shift_day_type: dict[str, bool],
) -> bool:
    """
    Try a random pair swap; keep it if it reduces the penalty.
    Returns True if an improvement was made.
    """
    ids = [c["id"] for c in consultants]
    if len(ids) < 2:
        return False

    c1, c2 = random.sample(ids, 2)
    d = random.choice(days)

    code1 = assignment_map.get((c1, d))
    code2 = assignment_map.get((c2, d))

    if code1 == code2:
        return False

    # Don't swap if either is on leave
    if d.isoformat() in leave_lookup[c1] or d.isoformat() in leave_lookup[c2]:
        return False

    # Compute current penalty for these two slots
    cur = (
        _check_sequence_violation(assignment_map, c1, d, code1, rules)
        + _no_weekend_penalty(d, code1, c1 in no_weekends_set)
        + _day_type_violation(d, code1, shift_day_type)
        + _check_sequence_violation(assignment_map, c2, d, code2, rules)
        + _no_weekend_penalty(d, code2, c2 in no_weekends_set)
        + _day_type_violation(d, code2, shift_day_type)
    )

    # Compute proposed penalty after swap
    prop = (
        _check_sequence_violation(assignment_map, c1, d, code2, rules)
        + _no_weekend_penalty(d, code2, c1 in no_weekends_set)
        + _day_type_violation(d, code2, shift_day_type)
        + _check_sequence_violation(assignment_map, c2, d, code1, rules)
        + _no_weekend_penalty(d, code1, c2 in no_weekends_set)
        + _day_type_violation(d, code1, shift_day_type)
    )

    if prop < cur:
        assignment_map[(c1, d)] = code2
        assignment_map[(c2, d)] = code1
        return True

    return False


# ---------------------------------------------------------------------------
# Validation (called from UI on manual edits)
# ---------------------------------------------------------------------------

def validate_assignment(
    assignment_map: dict[tuple, Optional[str]],
    consultant_id: str,
    check_date: date,
    proposed_code: Optional[str],
    rules: list[dict],
    no_weekends: bool,
    shift_day_type: dict[str, bool] | None = None,
) -> list[dict]:
    """
    Return a list of rule violations for a proposed assignment.
    Each violation: {'rule': rule_dict, 'penalty': int}
    """
    violations = []

    # Day-type check: weekend shift on weekday or weekday shift on weekend
    if shift_day_type and proposed_code:
        if _day_type_violation(check_date, proposed_code, shift_day_type) >= PENALTY_WEIGHT[3]:
            day_type = "weekend" if _is_weekend(check_date) else "weekday"
            shift_type = "weekend" if shift_day_type.get(proposed_code) else "weekday"
            violations.append({
                "rule": {
                    "description": f"Cannot assign a {shift_type} shift on a {day_type}",
                    "hardness": 3,
                },
                "penalty": PENALTY_WEIGHT[3],
            })
    for rule in rules:
        pre = rule.get("preceding_shift_code")
        fol = rule.get("following_shift_code")
        hardness = rule["hardness"]

        prev_date = check_date - timedelta(days=1)
        prev_code = assignment_map.get((consultant_id, prev_date))
        next_date = check_date + timedelta(days=1)
        next_code = assignment_map.get((consultant_id, next_date))

        violated = False
        if pre and fol:
            if prev_code == pre and proposed_code == fol:
                violated = True
            if proposed_code == pre and next_code == fol:
                violated = True

        if violated:
            violations.append({"rule": rule, "penalty": PENALTY_WEIGHT[hardness]})

    if no_weekends and proposed_code and _is_weekend(check_date):
        violations.append({
            "rule": {"description": "No weekend shifts", "hardness": 3},
            "penalty": PENALTY_WEIGHT[3],
        })

    return violations
