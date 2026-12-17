"""
Shift definitions service.

target_per_consultant has been removed from shift_definitions.
Per-consultant targets are now in the shift_targets table.
"""
from typing import Optional
from services.supabase_client import get_supabase


# ---------------------------------------------------------------------------
# Shift definitions
# ---------------------------------------------------------------------------

def list_shifts(department_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("shift_definitions").select("*").eq(
        "department_id", department_id
    ).order("code").execute().data or []


def create_shift(
    department_id: str,
    code: str,
    name: str,
    start_time: str,
    end_time: str,
    is_weekend: bool = False,
    is_block: bool = False,
    block_days: Optional[int] = None,
    block_start_day: Optional[int] = None,
    block_end_day: Optional[int] = None,
) -> dict:
    client = get_supabase()
    return client.table("shift_definitions").insert({
        "department_id": department_id,
        "code": code.strip().upper(),
        "name": name,
        "start_time": start_time,
        "end_time": end_time,
        "is_weekend": is_weekend,
        "is_block": is_block,
        "block_days": block_days,
        "block_start_day": block_start_day,
        "block_end_day": block_end_day,
    }).execute().data[0]


def update_shift(shift_id: str, updates: dict) -> dict:
    client = get_supabase()
    return client.table("shift_definitions").update(updates).eq(
        "id", shift_id
    ).execute().data[0]


def delete_shift(shift_id: str) -> None:
    client = get_supabase()
    client.table("shift_definitions").delete().eq("id", shift_id).execute()


# ---------------------------------------------------------------------------
# Per-consultant shift targets
# ---------------------------------------------------------------------------

def list_shift_targets(department_id: str) -> list[dict]:
    """Return all shift targets for a department."""
    client = get_supabase()
    return client.table("shift_targets").select("*").eq(
        "department_id", department_id
    ).execute().data or []


def get_shift_targets_for_consultant(consultant_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("shift_targets").select("*").eq(
        "consultant_id", consultant_id
    ).execute().data or []


def upsert_shift_target(
    department_id: str,
    consultant_id: str,
    shift_code: str,
    target_count: int,
) -> dict:
    client = get_supabase()
    return client.table("shift_targets").upsert({
        "department_id": department_id,
        "consultant_id": consultant_id,
        "shift_code": shift_code,
        "target_count": target_count,
    }, on_conflict="consultant_id,shift_code").execute().data[0]


def delete_shift_target(target_id: str) -> None:
    client = get_supabase()
    client.table("shift_targets").delete().eq("id", target_id).execute()


# ---------------------------------------------------------------------------
# Shift modifications (per-person)
# ---------------------------------------------------------------------------

def list_shift_modifications(department_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("shift_modifications").select("*").eq(
        "department_id", department_id
    ).execute().data or []


def upsert_shift_modification(
    department_id: str,
    consultant_id: str,
    shift_code: str,
    modification_label: str,
    notes: Optional[str] = None,
) -> dict:
    client = get_supabase()
    return client.table("shift_modifications").upsert({
        "department_id": department_id,
        "consultant_id": consultant_id,
        "shift_code": shift_code,
        "modification_label": modification_label,
        "notes": notes,
    }, on_conflict="consultant_id,shift_code").execute().data[0]


def delete_shift_modification(mod_id: str) -> None:
    client = get_supabase()
    client.table("shift_modifications").delete().eq("id", mod_id).execute()


# ---------------------------------------------------------------------------
# Rota notes (department free-text)
# ---------------------------------------------------------------------------

def get_rota_notes(department_id: str) -> str:
    client = get_supabase()
    rows = client.table("rota_notes").select("notes").eq(
        "department_id", department_id
    ).execute().data
    return rows[0]["notes"] if rows else ""


def save_rota_notes(department_id: str, notes: str) -> None:
    client = get_supabase()
    client.table("rota_notes").upsert({
        "department_id": department_id,
        "notes": notes,
        "updated_at": __import__("datetime").datetime.utcnow().isoformat(),
    }, on_conflict="department_id").execute()
