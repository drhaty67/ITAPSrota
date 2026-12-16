"""
Shift definitions service.
"""
from typing import Optional
from services.supabase_client import get_supabase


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
    target_per_consultant: Optional[int] = None,
) -> dict:
    client = get_supabase()
    return client.table("shift_definitions").insert({
        "department_id": department_id,
        "code": code.strip().upper(),
        "name": name,
        "start_time": start_time,
        "end_time": end_time,
        "is_weekend": is_weekend,
        "target_per_consultant": target_per_consultant,
    }).execute().data[0]


def update_shift(shift_id: str, updates: dict) -> dict:
    client = get_supabase()
    return client.table("shift_definitions").update(updates).eq(
        "id", shift_id
    ).execute().data[0]


def delete_shift(shift_id: str) -> None:
    client = get_supabase()
    client.table("shift_definitions").delete().eq("id", shift_id).execute()
