"""
Super-Admin: Manage Admin Accounts

Accessible ONLY to users with role='super_admin'.
All role mutations go through admin_service which uses the service-role key.
"""
import streamlit as st
from components.auth_guard import require_role
from components.sidebar import render_sidebar
from services.admin_service import (
    invite_admin,
    set_admin_role,
    deactivate_admin,
    reactivate_admin,
    delete_admin,
    list_all_admins,
    get_all_auth_users,
)

require_role("super_admin")
render_sidebar()

st.title("👥 Manage Admin Accounts")
st.divider()

# ------------------------------------------------------------------
# Current admins table
# ------------------------------------------------------------------
st.subheader("Current Admins")

profiles = list_all_admins()
auth_users = {u["id"]: u for u in get_all_auth_users()}

if not profiles:
    st.info("No admin accounts yet. Create one below.")
else:
    for p in profiles:
        auth_info = auth_users.get(p["id"], {})
        email = auth_info.get("email", "—")
        role = auth_info.get("role", "admin")
        if not p["is_active"]:
            status_badge = "🔴 Inactive"
        elif auth_info and not auth_info.get("last_sign_in_at"):
            status_badge = "⏳ Invited, not yet accepted"
        else:
            status_badge = "🟢 Active"

        with st.expander(f"{p['full_name']}  •  {p['department_name']}  •  {status_badge}"):
            col1, col2 = st.columns(2)
            col1.write(f"**Email:** {email}")
            col1.write(f"**Role:** {role}")
            col1.write(f"**Created:** {str(p.get('created_at', ''))[:10]}")
            col2.write(f"**Department:** {p['department_name']}")

            action_cols = st.columns(4)

            # Promote / demote
            if role == "admin":
                if action_cols[0].button("⬆ Promote to Super-Admin", key=f"promote_{p['id']}"):
                    set_admin_role(p["id"], "super_admin")
                    st.success(f"{p['full_name']} promoted to Super-Admin.")
                    st.rerun()
            else:
                if action_cols[0].button("⬇ Demote to Admin", key=f"demote_{p['id']}"):
                    set_admin_role(p["id"], "admin")
                    st.success(f"{p['full_name']} demoted to Admin.")
                    st.rerun()

            # Activate / deactivate
            if p["is_active"]:
                if action_cols[1].button("🔒 Deactivate", key=f"deact_{p['id']}"):
                    deactivate_admin(p["id"])
                    st.warning(f"{p['full_name']} deactivated.")
                    st.rerun()
            else:
                if action_cols[1].button("🔓 Reactivate", key=f"react_{p['id']}"):
                    reactivate_admin(p["id"])
                    st.success(f"{p['full_name']} reactivated.")
                    st.rerun()

            # Delete (irreversible — confirm via checkbox)
            confirm = action_cols[2].checkbox("Confirm delete", key=f"confirm_{p['id']}")
            if action_cols[3].button("🗑 Delete", key=f"del_{p['id']}", disabled=not confirm):
                delete_admin(p["id"])
                st.error(f"{p['full_name']} permanently deleted.")
                st.rerun()

st.divider()

# ------------------------------------------------------------------
# Create new admin
# ------------------------------------------------------------------
st.subheader("Invite a New Admin")
st.caption(
    "The new admin will receive an email with a link to choose their own password. "
    "They appear above as '⏳ Invited, not yet accepted' until they do."
)

invite_flash = st.session_state.pop("invite_flash", None)
if invite_flash:
    st.success(invite_flash)

with st.form("invite_admin_form", clear_on_submit=True):
    col_a, col_b = st.columns(2)
    first_name = col_a.text_input("First name")
    surname = col_b.text_input("Surname")
    email = st.text_input("Email address")
    col_c, col_d = st.columns(2)
    department_name = col_c.text_input(
        "Department", help="Type an existing department name exactly, or a new one to create it."
    )
    role_choice = col_d.selectbox(
        "Role",
        options=["admin", "super_admin"],
        format_func=lambda x: "Admin" if x == "admin" else "Super-admin",
    )
    invite_btn = st.form_submit_button("📧 Send invitation", use_container_width=True)

if invite_btn:
    email_clean = email.strip()
    if not all([first_name.strip(), surname.strip(), email_clean, department_name.strip()]):
        st.warning("First name, surname, email address and department are all required.")
    elif "@" not in email_clean or "." not in email_clean.split("@")[-1]:
        st.warning("Please enter a valid email address.")
    elif any(u.get("email", "").lower() == email_clean.lower() for u in auth_users.values()):
        st.error(f"An account for {email_clean} already exists.")
    else:
        with st.spinner("Sending invitation…"):
            try:
                invite_admin(first_name, surname, email_clean, department_name, role_choice)
                st.session_state["invite_flash"] = (
                    f"Invitation sent to {first_name.strip()} {surname.strip()} ({email_clean})."
                )
                st.rerun()
            except Exception as e:
                st.error(f"Could not send the invitation: {e}")
