"""
Rota generation algorithm (slot-based).

Every shift on every day (or every block, for block shifts) is a "unit" that
needs EXACTLY ONE doctor. Units are filled in date order.

Hard constraints (a doctor is never considered if any is broken):
  - not on leave on any date of the unit
  - not already working another shift on any date of the unit
  - "no weekends" doctors never take a unit that includes a Sat/Sun
  - hardness-3 sequence rules (e.g. no A after B)
  - shifts only run on days they apply to (weekday / weekend / block days)

Soft preferences (lower score wins):
  - hardness-1 and hardness-2 sequence rules (weights 1 and 5)
  - per-doctor targets: units still needed are preferred; exceeding a target
    is strongly discouraged
  - preference shifts, and an even spread of workload

The fill is repeated with random orderings and the best result is kept
(fewest unfilled units, then lowest penalty).
"""
from __future__ import annotations

import random
from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from utils.shift_calendar import build_units, count_shifts, shift_applies_on

PENALTY_WEIGHT = {1: 1, 2: 5, 3: 10_000}  # hardness-3 is "infinite cost"
ATTEMPTS = 40


def _date_range(start: date, end: date) -> list[date]:
    days = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)
    return days


def _is_weekend(d: date) -> bool:
    return d.weekday() >= 5


# ---------------------------------------------------------------------------
# Rule checking
# ---------------------------------------------------------------------------

def _check_sequence_violation(
    assignment_map: dict,
    consultant_id: str,
    check_date: date,
    proposed_code: Optional[str],
    rules: list[dict],
) -> int:
    """Penalty for giving proposed_code to consultant on check_date (checks day before and after)."""
    penalty = 0
    prev_code = assignment_map.get((consultant_id, check_date - timedelta(days=1)))
    next_code = assignment_map.get((consultant_id, check_date + timedelta(days=1)))

    for rule in rules:
        pre = rule.get("preceding_shift_code")
        fol = rule.get("following_shift_code")
        if not (pre and fol):
            continue
        w = PENALTY_WEIGHT[rule["hardness"]]
        if prev_code == pre and proposed_code == fol:
            penalty += w
        if proposed_code == pre and next_code == fol:
            penalty += w
    return penalty


# ---------------------------------------------------------------------------
# One generation attempt
# ---------------------------------------------------------------------------

def _attempt(
    units: list[dict],
    consultants: list[dict],
    rules: list[dict],
    leave_lookup: dict,
    no_weekends_set: set,
    targets: dict,
    codes_with_targets: set,
    forced_lookup: dict,
    pref_lookup: set,
) -> tuple[dict, int, list[dict]]:
    ids = [c["id"] for c in consultants]
    amap: dict[tuple, str] = {}
    counts: dict[tuple, int] = defaultdict(int)
    load: dict[str, int] = defaultdict(int)
    unfilled: list[dict] = []
    penalty = 0

    for u in units:
        code, dates = u["code"], u["dates"]

        forced = next(
            (forced_lookup[(code, d.isoformat())] for d in dates
             if (code, d.isoformat()) in forced_lookup),
            None,
        )
        candidates = [forced] if forced else random.sample(ids, len(ids))

        best_cid, best_score, best_pen = None, float("inf"), 0
        for cid in candidates:
            if any((cid, d) in amap for d in dates):
                continue
            if not forced:
                if any(d.isoformat() in leave_lookup[cid] for d in dates):
                    continue
                if cid in no_weekends_set and any(_is_weekend(d) for d in dates):
                    continue

            pen = sum(_check_sequence_violation(amap, cid, d, code, rules) for d in dates)
            if pen >= PENALTY_WEIGHT[3] and not forced:
                continue

            n = counts[(cid, code)]
            if code in codes_with_targets:
                tgt = targets.get((cid, code), 0)
                score = pen + 100 * max(0, n + 1 - tgt) - 5 * max(0, tgt - n)
            else:
                score = pen + 2 * n
            score += 0.05 * load[cid] + random.random() * 0.5
            if any((cid, code, d.isoformat()) in pref_lookup for d in dates):
                score -= 20

            if score < best_score:
                best_cid, best_score, best_pen = cid, score, pen

        if best_cid is None:
            unfilled.append(u)
            continue

        for d in dates:
            amap[(best_cid, d)] = code
        counts[(best_cid, code)] += 1
        load[best_cid] += len(dates)
        penalty += best_pen

    return amap, penalty, unfilled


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
) -> tuple[list[dict], int, list[str]]:
    """
    Generate a rota.

    Returns (assignments, penalty, warnings)
      assignments : dicts ready for bulk_upsert_assignments()
      penalty     : soft-rule penalty of the chosen rota (0 = none)
      warnings    : human-readable problems (unfilled shifts, missed targets)
    """
    period_id = rota_period["id"]
    days = _date_range(
        date.fromisoformat(rota_period["start_date"]),
        date.fromisoformat(rota_period["end_date"]),
    )

    leave_lookup: dict[str, set] = defaultdict(set)
    for le in leave_entries:
        leave_lookup[le["consultant_id"]].add(le["leave_date"])

    no_weekends_set = {c["id"] for c in consultants if c.get("no_weekends")}

    targets = {
        (t["consultant_id"], t["shift_code"]): int(t.get("target_count") or 0)
        for t in (shift_targets or [])
    }
    codes_with_targets = {code for (_, code), v in targets.items() if v > 0}

    forced_lookup = {
        (fs["shift_code"], fs["shift_date"]): fs["consultant_id"]
        for fs in fixed_shifts if fs.get("is_fixed")
    }
    pref_lookup = {
        (fs["consultant_id"], fs["shift_code"], fs["shift_date"])
        for fs in fixed_shifts if not fs.get("is_fixed")
    }

    units: list[dict] = []
    for s in shifts:
        for dates in build_units(s, days):
            units.append({"code": s["code"], "dates": dates})
    units.sort(key=lambda u: (u["dates"][0], u["code"]))

    best = None
    for _ in range(ATTEMPTS):
        amap, penalty, unfilled = _attempt(
            units, consultants, rules, leave_lookup, no_weekends_set,
            targets, codes_with_targets, forced_lookup, pref_lookup,
        )
        key = (len(unfilled), penalty)
        if best is None or key < best[0]:
            best = (key, amap, penalty, unfilled)
        if key == (0, 0):
            break

    _, amap, penalty, unfilled = best

    warnings: list[str] = []
    for u in unfilled:
        first, last = u["dates"][0], u["dates"][-1]
        span = first.strftime("%a %d %b") if first == last else (
            f"{first.strftime('%a %d %b')} to {last.strftime('%a %d %b')}"
        )
        warnings.append(
            f"Shift {u['code']} ({span}) could not be filled: nobody was available "
            "without breaking an absolute rule or leave."
        )

    assignments = [
        {
            "rota_period_id": period_id,
            "consultant_id": c["id"],
            "assignment_date": d.isoformat(),
            "shift_code": amap.get((c["id"], d)),
            "is_manual_edit": False,
        }
        for c in consultants
        for d in days
    ]

    # Report missed targets (a block counts once)
    final_counts = count_shifts(assignments, shifts)
    name_map = {c["id"]: c["full_name"] for c in consultants}
    for (cid, code), tgt in sorted(
        targets.items(), key=lambda x: (name_map.get(x[0][0], ""), x[0][1])
    ):
        got = final_counts.get((cid, code), 0)
        if tgt > 0 and got < tgt:
            warnings.append(f"{name_map.get(cid, '?')}: {got} of {tgt} requested {code} shifts.")

    return assignments, penalty, warnings


# ---------------------------------------------------------------------------
# Validation (called from the edit page)
# ---------------------------------------------------------------------------

def validate_assignment(
    assignment_map: dict,
    consultant_id: str,
    check_date: date,
    proposed_code: Optional[str],
    rules: list[dict],
    no_weekends: bool,
    shifts: list[dict] | None = None,
) -> list[dict]:
    """
    Return rule violations for a proposed assignment.
    Each violation: {'rule': {...description, hardness}, 'penalty': int}
    """
    violations = []

    if proposed_code and shifts:
        shift = next((s for s in shifts if s["code"] == proposed_code), None)
        if shift and not shift_applies_on(shift, check_date):
            violations.append({
                "rule": {
                    "description": f"Shift {proposed_code} does not run on a {check_date.strftime('%A')}",
                    "hardness": 3,
                },
                "penalty": PENALTY_WEIGHT[3],
            })

    if proposed_code:
        for (cid, d), code in assignment_map.items():
            if d == check_date and code == proposed_code and cid != consultant_id:
                violations.append({
                    "rule": {
                        "description": f"Shift {proposed_code} is already covered by another doctor on this date",
                        "hardness": 3,
                    },
                    "penalty": PENALTY_WEIGHT[3],
                })
                break

    for rule in rules:
        pre = rule.get("preceding_shift_code")
        fol = rule.get("following_shift_code")
        if not (pre and fol):
            continue
        prev_code = assignment_map.get((consultant_id, check_date - timedelta(days=1)))
        next_code = assignment_map.get((consultant_id, check_date + timedelta(days=1)))
        if (prev_code == pre and proposed_code == fol) or (proposed_code == pre and next_code == fol):
            violations.append({"rule": rule, "penalty": PENALTY_WEIGHT[rule["hardness"]]})

    if no_weekends and proposed_code and _is_weekend(check_date):
        violations.append({
            "rule": {"description": "No weekend shifts", "hardness": 3},
            "penalty": PENALTY_WEIGHT[3],
        })

    return violations
