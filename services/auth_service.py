"""
Authentication service.

Handles login, logout, password reset and session restoration.
Role is read from user_metadata which is ONLY writable via the Admin API
(service role key) — never from the browser or client-side code.

department_id is stored in admin_profiles (database), not in user_metadata.
get_department_id() fetches it once per session and caches it in session_state.
"""
import streamlit as st
from services.supabase_client import get_supabase


# ---------------------------------------------------------------------------
# Login / Logout
# ---------------------------------------------------------------------------

def login(email: str, password: str) -> bool:
    """
    Sign in with email + password.
    Returns True on success, False on failure.
    Stores user and session in st.session_state.
    """
    client = get_supabase()
    try:
        response = client.auth.sign_in_with_password(
            {"email": email, "password": password}
        )
        st.session_state["user"] = response.user
        st.session_state["session"] = response.session
        # Clear any stale cached profile data from a previous session
        st.session_state.pop("dept_id", None)
        st.session_state.pop("full_name", None)
        return True
    except Exception as e:
        st.error(f"Login failed: {e}")
        return False


def logout() -> None:
    """Sign out and clear session state."""
    try:
        get_supabase().auth.sign_out()
    except Exception:
        pass
    for key in ["user", "session", "dept_id", "full_name",
                "active_rota_period_id", "active_rota_period_label"]:
        st.session_state.pop(key, None)
    st.rerun()


# ---------------------------------------------------------------------------
# Password reset
# ---------------------------------------------------------------------------

def request_password_reset(email: str) -> bool:
    """
    Triggers Supabase's built-in password-reset email flow.
    Returns True if the request was sent (does not confirm the email exists).
    """
    client = get_supabase()
    try:
        client.auth.reset_password_email(email)
        return True
    except Exception as e:
        st.error(f"Could not send reset email: {e}")
        return False


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

def get_current_user():
    """Return the currently logged-in user object, or None."""
    return st.session_state.get("user")


def get_current_role() -> str:
    """
    Return the role string from user_metadata.
    Falls back to 'admin' if not set (defence-in-depth; super_admin is
    always set explicitly via the Admin API).
    """
    user = get_current_user()
    if user is None:
        return ""
    metadata = user.user_metadata or {}
    return metadata.get("role", "admin")


def get_department_id() -> str:
    """
    Return the department_id for the logged-in admin.

    Fetches from admin_profiles on first call per session, then caches
    in st.session_state["dept_id"] to avoid repeated DB round-trips.

    Returns an empty string if the profile row does not exist yet
    (e.g. a super_admin without a department).
    """
    if "dept_id" in st.session_state:
        return st.session_state["dept_id"]

    user = get_current_user()
    if user is None:
        return ""

    try:
        rows = get_supabase().table("admin_profiles").select(
            "department_id, full_name"
        ).eq("id", str(user.id)).execute().data
    except Exception:
        return ""

    if rows and rows[0].get("department_id"):
        st.session_state["dept_id"] = rows[0]["department_id"]
        st.session_state["full_name"] = rows[0].get("full_name", "")
        return st.session_state["dept_id"]

    return ""


def get_full_name() -> str:
    """Return the admin's display name from their profile."""
    if "full_name" in st.session_state:
        return st.session_state["full_name"]
    # Trigger the profile fetch which also caches full_name
    get_department_id()
    return st.session_state.get("full_name", "")


def restore_session() -> None:
    """
    Re-attach the stored JWT to the Supabase client on each page load.
    Call this near the top of every page after require_login().
    """
    session = st.session_state.get("session")
    if session:
        try:
            get_supabase().auth.set_session(
                session.access_token, session.refresh_token
            )
        except Exception:
            # Token expired — force re-login
            for key in ["user", "session", "dept_id", "full_name"]:
                st.session_state.pop(key, None)
            st.rerun()
