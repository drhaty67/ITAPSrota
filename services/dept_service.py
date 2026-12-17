"""
Department service — staff type and department-level settings.
"""
from services.supabase_client import get_supabase


def get_staff_type(department_id: str) -> str:
    """
    Return 'consultant' or 'resident' for the department.
    Defaults to 'consultant' if the row or column is missing.
    """
    if not department_id:
        return "consultant"
    client = get_supabase()
    rows = client.table("departments").select("staff_type").eq(
        "id", department_id
    ).execute().data
    if rows and rows[0].get("staff_type"):
        return rows[0]["staff_type"]
    return "consultant"


def set_staff_type(department_id: str, staff_type: str) -> None:
    """Set the staff type for a department ('consultant' or 'resident')."""
    client = get_supabase()
    client.table("departments").update({"staff_type": staff_type}).eq(
        "id", department_id
    ).execute()


def staff_label(department_id: str) -> str:
    """Return the capitalised label to use in UI ('Consultant' or 'Resident Doctor')."""
    t = get_staff_type(department_id)
    return "Consultant" if t == "consultant" else "Resident Doctor"


def staff_label_plural(department_id: str) -> str:
    t = get_staff_type(department_id)
    return "Consultants" if t == "consultant" else "Resident Doctors"
