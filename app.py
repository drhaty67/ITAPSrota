"""
ITAPSrota — Entry point / Login page.

This is the root page Streamlit renders first.
Authenticated users are routed to their role-appropriate dashboard.
"""
from pathlib import Path

import streamlit as st
from services.auth_service import (
    login, request_password_reset, get_current_user, get_current_role, set_password_from_link,
)

st.set_page_config(
    page_title="ITAPS rota maker",
    page_icon="🏥",
    layout="centered",
)

LOGO_PATH = Path(__file__).parent / "assets" / "uhl_itaps_logo.png"

# ------------------------------------------------------------------
# Arriving from an invitation or password-reset email
#   link format: <app url>?token_hash=...&type=invite|recovery
# ------------------------------------------------------------------
token_hash = st.query_params.get("token_hash")
link_type = st.query_params.get("type")

if token_hash and link_type in ("invite", "recovery"):
    if LOGO_PATH.exists():
        st.image(str(LOGO_PATH), use_container_width=True)
    st.title("ITAPS rota maker")
    if link_type == "invite":
        st.subheader("Welcome — choose your password")
        st.caption("You have been invited to manage a rota. Choose a password to finish setting up your account.")
    else:
        st.subheader("Choose a new password")

    with st.form("set_password_form"):
        pw1 = st.text_input("New password", type="password", help="At least 8 characters.")
        pw2 = st.text_input("Confirm new password", type="password")
        set_btn = st.form_submit_button("Set password", type="primary", use_container_width=True)

    if set_btn:
        if len(pw1) < 8:
            st.warning("Your password must be at least 8 characters.")
        elif pw1 != pw2:
            st.warning("The two passwords do not match.")
        else:
            with st.spinner("Saving your password…"):
                try:
                    set_password_from_link(token_hash, link_type, pw1)
                except Exception as e:
                    st.error(
                        "This link is invalid or has expired. Links can only be used once. "
                        f"Ask your super-admin for a new invitation, or use Reset Password. ({e})"
                    )
                else:
                    st.query_params.clear()
                    st.session_state["login_flash"] = "Your password has been set. Please sign in."
                    st.rerun()

    if st.button("Back to sign in"):
        st.query_params.clear()
        st.rerun()
    st.stop()

# If already logged in, route immediately to the correct dashboard.
user = get_current_user()
if user:
    role = get_current_role()
    if role == "super_admin":
        st.switch_page("pages/10_Manage_Admins.py")
    else:
        st.switch_page("pages/01_Dashboard.py")

# ------------------------------------------------------------------
# Login UI
# ------------------------------------------------------------------
if LOGO_PATH.exists():
    st.image(str(LOGO_PATH), use_container_width=True)
st.title("ITAPS rota maker")
st.caption("Medical Rota Administration System")
st.divider()

login_flash = st.session_state.pop("login_flash", None)
if login_flash:
    st.success(login_flash)

tab_login, tab_reset = st.tabs(["Sign In", "Reset Password"])

with tab_login:
    with st.form("login_form"):
        email = st.text_input("Email address")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign In", use_container_width=True)

    if submitted:
        if not email or not password:
            st.warning("Please enter both email and password.")
        else:
            with st.spinner("Signing in…"):
                success = login(email, password)
            if success:
                role = get_current_role()
                if role == "super_admin":
                    st.switch_page("pages/10_Manage_Admins.py")
                else:
                    st.switch_page("pages/01_Dashboard.py")

with tab_reset:
    st.write("Enter your email address and we'll send you a password reset link.")
    with st.form("reset_form"):
        reset_email = st.text_input("Email address", key="reset_email")
        reset_submitted = st.form_submit_button("Send Reset Link", use_container_width=True)

    if reset_submitted:
        if not reset_email:
            st.warning("Please enter your email address.")
        else:
            with st.spinner("Sending reset email…"):
                sent = request_password_reset(reset_email)
            if sent:
                st.success(
                    "If that email is registered, a password reset link has been sent. "
                    "Please check your inbox."
                )
