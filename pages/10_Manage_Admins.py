"""
Super-Admin: Manage Admin Accounts

Accessible ONLY to users with role='super_admin'.
All role mutations go through admin_service which uses the service-role key.
"""
import streamlit as st
from components.auth_guard import require_role
from components.sidebar import render_sidebar
from services.admin_service import (
    create_admin,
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
        status_badge = "🟢 Active" if p["is_active"] else "🔴 Inactive"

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
st.subheader("Create New Admin Account")

with st.form("create_admin_form"):
    col_a, col_b = st.columns(2)
    full_name = col_a.text_input("Full name")
    email = col_b.text_input("Email address")
    col_c, col_d = st.columns(2)
    password = col_c.text_input("Initial password", type="password")
    department_name = col_d.text_input("Department name")
    role_choice = st.selectbox(
        "Role",
        options=["admin", "super_admin"],
        help="Only Super-Admin can assign the super_admin role.",
    )
    create_btn = st.form_submit_button("Create Account", use_container_width=True)

if create_btn:
    if not all([full_name, email, password, department_name]):
        st.warning("All fields are required.")
    else:
        with st.spinner("Creating account…"):
            try:
                result = create_admin(email, password, full_name, department_name, role_choice)
                st.success(
                    f"Account created for {full_name} ({email}) "
                    f"as {role_choice} in department '{department_name}'."
                )
                st.rerun()
            except Exception as e:
                st.error(f"Failed to create account: {e}")
