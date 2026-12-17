"""
Rota period service — CRUD for rota periods and assignments.
"""
from typing import Optional
from services.supabase_client import get_supabase


def list_rota_periods(department_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("rota_periods").select("*").eq(
        "department_id", department_id
    ).order("start_date", desc=True).execute().data or []


def get_rota_period(rota_period_id: str) -> Optional[dict]:
    client = get_supabase()
    rows = client.table("rota_periods").select("*").eq(
        "id", rota_period_id
    ).execute().data
    return rows[0] if rows else None


def create_rota_period(
    department_id: str,
    label: str,
    start_date: str,
    end_date: str,
) -> dict:
    client = get_supabase()
    return client.table("rota_periods").insert({
        "department_id": department_id,
        "label": label,
        "start_date": start_date,
        "end_date": end_date,
        "status": "draft",
    }).execute().data[0]


def update_rota_period(rota_period_id: str, updates: dict) -> dict:
    client = get_supabase()
    return client.table("rota_periods").update(updates).eq(
        "id", rota_period_id
    ).execute().data[0]


def finalise_rota_period(rota_period_id: str) -> dict:
    from datetime import datetime, timezone
    return update_rota_period(rota_period_id, {
        "status": "finalised",
        "finalised_at": datetime.now(timezone.utc).isoformat(),
    })


def delete_rota_period(rota_period_id: str) -> None:
    client = get_supabase()
    client.table("rota_periods").delete().eq("id", rota_period_id).execute()


# ---------------------------------------------------------------------------
# Rota assignments
# ---------------------------------------------------------------------------

def get_assignments(rota_period_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("rota_assignments").select("*").eq(
        "rota_period_id", rota_period_id
    ).order("assignment_date").execute().data or []


def upsert_assignment(
    rota_period_id: str,
    consultant_id: str,
    assignment_date: str,
    shift_code: Optional[str],
    is_manual_edit: bool = False,
) -> dict:
    client = get_supabase()
    return client.table("rota_assignments").upsert({
        "rota_period_id": rota_period_id,
        "consultant_id": consultant_id,
        "assignment_date": assignment_date,
        "shift_code": shift_code,
        "is_manual_edit": is_manual_edit,
    }, on_conflict="rota_period_id,consultant_id,assignment_date").execute().data[0]


def bulk_upsert_assignments(assignments: list[dict]) -> None:
    """Insert or replace a list of assignment dicts efficiently."""
    if not assignments:
        return
    client = get_supabase()
    client.table("rota_assignments").upsert(
        assignments,
        on_conflict="rota_period_id,consultant_id,assignment_date",
    ).execute()


def delete_assignments(rota_period_id: str) -> None:
    """Clear all assignments for a rota period (used before regeneration)."""
    client = get_supabase()
    client.table("rota_assignments").delete().eq(
        "rota_period_id", rota_period_id
    ).execute()
