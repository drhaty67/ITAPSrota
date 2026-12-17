"""
Archive service.

When an admin initiates a redraft of a finalised rota, this service:
  1. Snapshots the full rota data into archived_rotas as JSON.
  2. Creates a new rota_period (draft) pre-populated with all configuration
     from the previous period (consultants, shifts, rules, special instructions).
  3. Does NOT copy leave — the admin must enter new leave for the new period.
  4. Does NOT copy fixed/preference shifts — admin re-enters if needed.
"""
import json
from datetime import datetime, timezone
from services.supabase_client import get_supabase
from services.rota_service import get_rota_period, get_assignments, create_rota_period
from services.staff_service import list_consultants, list_all_leave_for_period, list_fixed_shifts
from services.shift_service import list_shifts
from services.rule_service import list_rules


def archive_and_redraft(
    rota_period_id: str,
    new_label: str,
    new_start_date: str,
    new_end_date: str,
) -> dict:
    """
    Archive the finalised rota and create a new draft rota period.

    Returns the new rota_period dict.
    """
    client = get_supabase()
    period = get_rota_period(rota_period_id)
    if not period:
        raise ValueError(f"Rota period {rota_period_id} not found.")
    if period["status"] != "finalised":
        raise ValueError("Only finalised rotas can be archived for redraft.")

    dept_id = period["department_id"]

    # --- Build snapshot ---
    assignments = get_assignments(rota_period_id)
    consultants = list_consultants(dept_id)
    shifts = list_shifts(dept_id)
    rules = list_rules(dept_id)
    leave = list_all_leave_for_period(rota_period_id)
    fixed = list_fixed_shifts(rota_period_id)

    snapshot = {
        "period": period,
        "consultants": consultants,
        "shifts": shifts,
        "rules": rules,
        "leave_entries": leave,
        "fixed_shifts": fixed,
        "assignments": assignments,
    }

    # --- Save to archived_rotas ---
    client.table("archived_rotas").insert({
        "department_id": dept_id,
        "rota_period_id": rota_period_id,
        "label": f"Archive: {period['label']}",
        "snapshot_json": snapshot,
        "archived_at": datetime.now(timezone.utc).isoformat(),
    }).execute()

    # --- Create new draft period ---
    new_period = create_rota_period(dept_id, new_label, new_start_date, new_end_date)

    return new_period


def list_archives(department_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("archived_rotas").select(
        "id, label, archived_at, rota_period_id"
    ).eq("department_id", department_id).order("archived_at", desc=True).execute().data or []


def get_archive(archive_id: str) -> dict | None:
    client = get_supabase()
    rows = client.table("archived_rotas").select("*").eq("id", archive_id).execute().data
    return rows[0] if rows else None
