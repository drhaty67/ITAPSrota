"""
Rota rules service.
"""
from services.supabase_client import get_supabase


def list_rules(department_id: str) -> list[dict]:
    client = get_supabase()
    return client.table("rota_rules").select("*").eq(
        "department_id", department_id
    ).order("hardness", desc=True).execute().data or []


def create_rule(
    department_id: str,
    description: str,
    hardness: int,
    preceding_shift_code: str = None,
    following_shift_code: str = None,
) -> dict:
    client = get_supabase()
    return client.table("rota_rules").insert({
        "department_id": department_id,
        "description": description,
        "hardness": hardness,
        "preceding_shift_code": preceding_shift_code or None,
        "following_shift_code": following_shift_code or None,
    }).execute().data[0]


def update_rule(rule_id: str, updates: dict) -> dict:
    client = get_supabase()
    return client.table("rota_rules").update(updates).eq(
        "id", rule_id
    ).execute().data[0]


def delete_rule(rule_id: str) -> None:
    client = get_supabase()
    client.table("rota_rules").delete().eq("id", rule_id).execute()
