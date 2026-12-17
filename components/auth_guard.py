"""
Auth guard utilities.

Call require_login() as the FIRST line of every protected page.
Call require_role("super_admin") on super-admin-only pages.
"""
import streamlit as st
from services.auth_service import get_current_user, get_current_role, restore_session


def require_login() -> None:
    """
    Redirect to login if the user is not authenticated.
    Also restores the Supabase JWT so API calls are authenticated.
    """
    user = get_current_user()
    if user is None:
        st.warning("You must be logged in to view this page.")
        st.stop()
    restore_session()


def require_role(role: str) -> None:
    """
    Ensure the user has the required role.
    Call AFTER require_login().
    """
    require_login()
    current_role = get_current_role()
    if current_role != role:
        st.error("You do not have permission to view this page.")
        st.stop()
