"""
Admin management service — SUPER-ADMIN USE ONLY.

All role assignments happen here via the Supabase Admin API using the
service-role key.  Regular admin clients CANNOT call these functions because:
  1. Pages that import this module are gated behind require_role("super_admin").
  2. The service-role key is never sent to the browser.
  3. Supabase's Admin API rejects calls made without the service-role key.
"""
from typing import Optional
from services.supabase_client import get_admin_client, get_supabase


def create_admin(
    email: str,
    password: str,
    full_name: str,
    department_name: str,
    role: str = "admin",
) -> dict:
    """
    Create a new user via the Admin API and insert their profile + department.

    Parameters
    ----------
    email          : new user's email
    password       : initial password (user should reset on first login)
    full_name      : display name
    department_name: name of the department to create or link
    role           : 'admin' or 'super_admin' — set in app_metadata

    Returns the created user dict on success; raises on failure.
    """
    if role not in ("admin", "super_admin"):
        raise ValueError(f"Invalid role: {role!r}")

    admin_client = get_admin_client()
    anon_client = get_supabase()

    # 1. Create the Auth user. The role goes in app_metadata, which users cannot edit.
    user_response = admin_client.auth.admin.create_user({
        "email": email,
        "password": password,
        "user_metadata": {"full_name": full_name},
        "app_metadata": {"role": role},
        "email_confirm": True,          # skip confirmation email for admin-created accounts
    })
    new_user = user_response.user

    # 2. Upsert the department.
    dept_resp = anon_client.table("departments").upsert(
        {"name": department_name}, on_conflict="name"
    ).execute()
    department_id = dept_resp.data[0]["id"]

    # 3. Insert the admin profile (service client bypasses RLS for the insert).
    admin_client.table("admin_profiles").insert({
        "id": str(new_user.id),
        "full_name": full_name,
        "department_id": department_id,
        "is_active": True,
    }).execute()

    return {"user": new_user, "department_id": department_id}


def invite_admin(
    first_name: str,
    surname: str,
    email: str,
    department_name: str,
    role: str = "admin",
) -> dict:
    """
    Invite a new admin by email. Supabase sends them a link to choose their
    own password. Their profile and department are set up straight away so
    the account works as soon as they accept.

    If setting up the profile fails, the invited user is deleted again so no
    half-created account is left behind.
    """
    import os

    if role not in ("admin", "super_admin"):
        raise ValueError(f"Invalid role: {role!r}")

    full_name = f"{first_name.strip()} {surname.strip()}"
    admin_client = get_admin_client()

    # "data" becomes user_metadata, which the user can edit, so no role goes here.
    options = {
        "data": {
            "full_name": full_name,
            "first_name": first_name.strip(),
            "surname": surname.strip(),
        }
    }
    app_url = os.environ.get("APP_URL", "").strip()
    if app_url:
        options["redirect_to"] = app_url

    response = admin_client.auth.admin.invite_user_by_email(email.strip(), options)
    new_user = response.user

    try:
        # Role goes in app_metadata (only the service-role key can set it)
        admin_client.auth.admin.update_user_by_id(
            str(new_user.id), {"app_metadata": {"role": role}}
        )
        dept_resp = admin_client.table("departments").upsert(
            {"name": department_name.strip()}, on_conflict="name"
        ).execute()
        department_id = dept_resp.data[0]["id"]

        admin_client.table("admin_profiles").insert({
            "id": str(new_user.id),
            "full_name": full_name,
            "department_id": department_id,
            "is_active": True,
        }).execute()
    except Exception:
        admin_client.auth.admin.delete_user(str(new_user.id))
        raise

    return {"user": new_user, "department_id": department_id}


def set_admin_role(user_id: str, role: str) -> None:
    """
    Promote or demote a user's role.
    Only callable from super-admin pages.
    """
    if role not in ("admin", "super_admin"):
        raise ValueError(f"Invalid role: {role!r}")
    admin_client = get_admin_client()
    admin_client.auth.admin.update_user_by_id(
        user_id,
        {"app_metadata": {"role": role}},
    )


def deactivate_admin(user_id: str) -> None:
    """Disable an admin's account (soft delete — preserves data)."""
    admin_client = get_admin_client()
    # Ban the user in Supabase Auth so they cannot log in.
    admin_client.auth.admin.update_user_by_id(user_id, {"ban_duration": "876600h"})
    # Mark profile inactive.
    admin_client.table("admin_profiles").update({"is_active": False}).eq("id", user_id).execute()


def reactivate_admin(user_id: str) -> None:
    """Re-enable a previously deactivated admin account."""
    admin_client = get_admin_client()
    admin_client.auth.admin.update_user_by_id(user_id, {"ban_duration": "none"})
    admin_client.table("admin_profiles").update({"is_active": True}).eq("id", user_id).execute()


def delete_admin(user_id: str) -> None:
    """Permanently delete an admin and their Auth account."""
    admin_client = get_admin_client()
    # Profile is deleted by cascade when the Auth user is removed.
    admin_client.auth.admin.delete_user(user_id)


def list_all_admins() -> list[dict]:
    """Return all admin profiles joined with their department name."""
    admin_client = get_admin_client()
    response = admin_client.table("admin_profiles").select(
        "id, full_name, is_active, created_at, departments(name)"
    ).execute()
    rows = response.data or []
    # Flatten nested department name.
    result = []
    for row in rows:
        dept = row.pop("departments", None) or {}
        row["department_name"] = dept.get("name", "—")
        result.append(row)
    return result


def get_all_auth_users() -> list[dict]:
    """Return raw Auth user list (includes email and user_metadata)."""
    admin_client = get_admin_client()
    response = admin_client.auth.admin.list_users()
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "role": (u.app_metadata or {}).get("role", "admin"),
            "created_at": u.created_at,
            # None until the person has signed in at least once (e.g. invite not yet accepted)
            "last_sign_in_at": getattr(u, "last_sign_in_at", None),
        }
        for u in response
    ]
