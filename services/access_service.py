"""
Cross-department access request service.
"""
from datetime import datetime, timezone
from services.supabase_client import get_supabase


def submit_access_request(requesting_admin_id: str, target_department_id: str) -> dict:
    client = get_supabase()
    return client.table("access_requests").upsert({
        "requesting_admin_id": requesting_admin_id,
        "target_department_id": target_department_id,
        "status": "pending",
        "requested_at": datetime.now(timezone.utc).isoformat(),
    }, on_conflict="requesting_admin_id,target_department_id").execute().data[0]


def resolve_access_request(
    request_id: str,
    resolved_by_id: str,
    new_status: str,  # 'approved' | 'denied' | 'revoked'
) -> dict:
    client = get_supabase()
    return client.table("access_requests").update({
        "status": new_status,
        "resolved_at": datetime.now(timezone.utc).isoformat(),
        "resolved_by": resolved_by_id,
    }).eq("id", request_id).execute().data[0]


def revoke_access(request_id: str, revoked_by_id: str) -> dict:
    return resolve_access_request(request_id, revoked_by_id, "revoked")


def list_pending_requests() -> list[dict]:
    """All pending requests — for super-admin view."""
    client = get_supabase()
    return client.table("access_requests").select(
        "*, admin_profiles!requesting_admin_id(full_name), "
        "departments!target_department_id(name)"
    ).eq("status", "pending").execute().data or []


def list_all_requests() -> list[dict]:
    """All requests regardless of status — for super-admin view."""
    client = get_supabase()
    return client.table("access_requests").select(
        "*, admin_profiles!requesting_admin_id(full_name), "
        "departments!target_department_id(name)"
    ).order("requested_at", desc=True).execute().data or []


def list_my_requests(requesting_admin_id: str) -> list[dict]:
    """Requests submitted by the calling admin."""
    client = get_supabase()
    return client.table("access_requests").select(
        "*, departments!target_department_id(name)"
    ).eq("requesting_admin_id", requesting_admin_id).order(
        "requested_at", desc=True
    ).execute().data or []


def list_requests_for_my_department(department_id: str) -> list[dict]:
    """Requests targeting the calling admin's department."""
    client = get_supabase()
    return client.table("access_requests").select(
        "*, admin_profiles!requesting_admin_id(full_name)"
    ).eq("target_department_id", department_id).execute().data or []


def list_departments_for_access_request() -> list[dict]:
    """All departments (for the access-request dropdown)."""
    client = get_supabase()
    return client.table("departments").select("id, name").execute().data or []
