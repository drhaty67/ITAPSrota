"""
Authentication service.

Handles login, logout, password reset and session restoration.
Role is read from user_metadata which is ONLY writable via the Admin API
(service role key) — never from the browser or client-side code.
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
    for key in ["user", "session"]:
        st.session_state.pop(key, None)
    st.switch_page("app.py")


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
            for key in ["user", "session"]:
                st.session_state.pop(key, None)
            st.switch_page("app.py")
