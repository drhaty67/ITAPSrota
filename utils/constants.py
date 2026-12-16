"""Application-wide constants."""

ROLES = ("admin", "super_admin")

LEAVE_TYPES = {
    "annual":      "Annual Leave",
    "study":       "Study Leave",
    "not_on_call": "Not On Call",
}

HARDNESS_LABELS = {
    3: "3 — Absolute (never violated)",
    2: "2 — Mildly hard (avoided if possible)",
    1: "1 — Soft (best effort)",
}

WEEKEND_BG_HEX = "FFD9B3"
HEADER_BG_HEX  = "2F5496"
