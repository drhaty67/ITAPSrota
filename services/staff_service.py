"""
Staff service — consultant CRUD and leave management.
"""
from uuid import UUID
from typing import Optional
from services.supabase_client import get_supabase

# Default colour palette for consultants (hex strings without #)
_COLOUR_PALETTE = [
    "4472C4", "ED7D31", "A9D18E", "FF0000", "FFC000",
    "00B0F0", "7030A0", "00B050", "FF7F7F", "BDD7EE",
    "F4B942", "C55A11", "843C0C", "833C00", "375623",
    "1F3864", "BF8F00", "984807", "595959", "D6DCE4",
]


def get_next_colour(department_id: str) -> str:
    """Pick the next unused colour for a consultant in this department."""
    client = get_supabase()
    used = client.table("consultants").select("colour_hex").eq(
        "department_id", department_id
    ).execute().data or []
    used_set = {r["colour_hex"] for r in used if r.get("colour_hex")}
    for colour in _COLOUR_PALETTE:
        if colour not in used_set:
            return colour
    return _COLOUR_PALETTE[len(used_set) % len(_COLOUR_PALETTE)]


def list_consultants(department_id: str, active_only: bool = True) -> list[dict]:
    client = get_supabase()
    q = client.table("consultants").select("*").eq("department_id", department_id)
    if active_only:
        q = q.eq("is_active", True)
    return q.order("full_name").execute().data or []


def create_consultant(
    department_id: str,
    full_name: str,
    wte: float = 1.0,   # no longer shown in the UI; column kept for compatibility
    special_instructions: Optional[str] = None,
    no_weekends: bool = False,
) -> dict:
    client = get_supabase()
    colour = get_next_colour(department_id)
    row = {
        "department_id": department_id,
        "full_name": full_name,
        "wte": wte,
        "special_instructions": special_instructions,
        "no_weekends": no_weekends,
        "colour_hex": colour,
        "is_active": True,
    }
    return client.table("consultants").insert(row).execute().data[0]


def update_consultant(consultant_id: str, updates: dict) -> dict:
    client = get_supabase()
    return client.table("consultants").update(updates).eq(
        "id", consultant_id
    ).execute().data[0]


def deactivate_consultant(consultant_id: str) -> None:
    update_consultant(consultant_id, {"is_active": False})


# ---------------------------------------------------------------------------
# Leave entries
# ---------------------------------------------------------------------------

def list_leave(consultant_id: str, rota_period_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("leave_entries").select("*").eq(
        "consultant_id", consultant_id
    ).eq("rota_period_id", rota_period_id).order("leave_date").execute().data or []


def add_leave(
    consultant_id: str,
    rota_period_id: str,
    leave_type: str,
    leave_date: str,
) -> dict:
    client = get_supabase()
    return client.table("leave_entries").upsert({
        "consultant_id": consultant_id,
        "rota_period_id": rota_period_id,
        "leave_type": leave_type,
        "leave_date": leave_date,
    }, on_conflict="consultant_id,rota_period_id,leave_type,leave_date").execute().data[0]


def delete_leave(leave_id: str) -> None:
    client = get_supabase()
    client.table("leave_entries").delete().eq("id", leave_id).execute()


def add_leave_range(
    consultant_id: str,
    rota_period_id: str,
    leave_type: str,
    start_date,
    end_date,
) -> int:
    """Record leave for every date from start_date to end_date inclusive. Returns days added."""
    from datetime import timedelta
    rows = []
    d = start_date
    while d <= end_date:
        rows.append({
            "consultant_id": consultant_id,
            "rota_period_id": rota_period_id,
            "leave_type": leave_type,
            "leave_date": d.isoformat(),
        })
        d += timedelta(days=1)
    if rows:
        get_supabase().table("leave_entries").upsert(
            rows, on_conflict="consultant_id,rota_period_id,leave_type,leave_date"
        ).execute()
    return len(rows)


def delete_leave_ids(leave_ids: list[str]) -> None:
    """Delete several leave entries at once (used to remove a whole range)."""
    if leave_ids:
        get_supabase().table("leave_entries").delete().in_("id", leave_ids).execute()


def group_leave_ranges(leave_entries: list[dict]) -> list[dict]:
    """
    Collapse single-day leave rows into consecutive ranges of the same type.
    Returns [{'leave_type', 'start', 'end', 'ids'}], sorted by start date.
    """
    from datetime import date, timedelta
    rows = sorted(leave_entries, key=lambda r: (r["leave_type"], r["leave_date"]))
    ranges: list[dict] = []
    for r in rows:
        d = date.fromisoformat(r["leave_date"])
        last = ranges[-1] if ranges else None
        if last and last["leave_type"] == r["leave_type"] and last["end"] + timedelta(days=1) == d:
            last["end"] = d
            last["ids"].append(r["id"])
        else:
            ranges.append({"leave_type": r["leave_type"], "start": d, "end": d, "ids": [r["id"]]})
    return sorted(ranges, key=lambda x: x["start"])


def list_all_leave_for_period(rota_period_id: str) -> list[dict]:
    """Return all leave entries for all consultants in a rota period."""
    client = get_supabase()
    return client.table("leave_entries").select("*").eq(
        "rota_period_id", rota_period_id
    ).execute().data or []


# ---------------------------------------------------------------------------
# Fixed / preference shifts
# ---------------------------------------------------------------------------

def list_fixed_shifts(rota_period_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("fixed_shifts").select("*").eq(
        "rota_period_id", rota_period_id
    ).execute().data or []


def upsert_fixed_shift(
    consultant_id: str,
    rota_period_id: str,
    shift_date: str,
    shift_code: str,
    is_fixed: bool = True,
) -> dict:
    client = get_supabase()
    return client.table("fixed_shifts").upsert({
        "consultant_id": consultant_id,
        "rota_period_id": rota_period_id,
        "shift_date": shift_date,
        "shift_code": shift_code,
        "is_fixed": is_fixed,
    }, on_conflict="consultant_id,rota_period_id,shift_date").execute().data[0]


def delete_fixed_shift(fixed_shift_id: str) -> None:
    client = get_supabase()
    client.table("fixed_shifts").delete().eq("id", fixed_shift_id).execute()
