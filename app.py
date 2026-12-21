"""
ITAPSrota — Entry point / Login page.

This is the root page Streamlit renders first.
Authenticated users are routed to their role-appropriate dashboard.
"""
from pathlib import Path

import streamlit as st
from services.auth_service import login, request_password_reset, get_current_user, get_current_role

st.set_page_config(
    page_title="ITAPS rota maker",
    page_icon="🏥",
    layout="centered",
)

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
LOGO_PATH = Path(__file__).parent / "assets" / "uhl_itaps_logo.png"
if LOGO_PATH.exists():
    st.image(str(LOGO_PATH), use_container_width=True)
st.title("ITAPS rota maker")
st.caption("Medical Rota Administration System")
st.divider()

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
