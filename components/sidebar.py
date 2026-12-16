"""
Shared sidebar component.

Renders the user's name, department, role badge, and logout button.
Call render_sidebar() near the top of every protected page (after require_login).
"""
import streamlit as st
from services.auth_service import get_current_user, get_current_role, logout


def render_sidebar() -> None:
    user = get_current_user()
    if not user:
        return

    metadata = user.user_metadata or {}
    full_name = metadata.get("full_name", user.email)
    role = get_current_role()
    dept_id = metadata.get("department_id", "")

    with st.sidebar:
        st.markdown("## 🏥 ITAPSrota")
        st.divider()

        # User info
        role_badge = "🔑 Super-Admin" if role == "super_admin" else "👤 Admin"
        st.markdown(f"**{full_name}**")
        st.caption(role_badge)
        if dept_id:
            # Fetch department name
            try:
                from services.supabase_client import get_supabase
                dept_rows = get_supabase().table("departments").select("name").eq(
                    "id", dept_id
                ).execute().data
                if dept_rows:
                    st.caption(f"📌 {dept_rows[0]['name']}")
            except Exception:
                pass

        st.divider()

        # Navigation links
        if role == "super_admin":
            st.markdown("**Super-Admin**")
            st.page_link("pages/super_admin/1_Manage_Admins.py",   label="👥 Manage Admins")
            st.page_link("pages/super_admin/2_All_Rotas.py",        label="🌐 All Rotas")
            st.page_link("pages/super_admin/3_Access_Requests.py",  label="🔑 Access Requests")
        else:
            st.markdown("**Navigation**")
            st.page_link("pages/admin/1_Dashboard.py",      label="🏠 Dashboard")
            st.page_link("pages/admin/2_Setup_Rota.py",     label="📅 Rota Periods")
            st.page_link("pages/admin/3_Configure_Staff.py",label="👨‍⚕️ Staff")
            st.page_link("pages/admin/4_Configure_Shifts.py",label="⏰ Shifts")
            st.page_link("pages/admin/5_Configure_Rules.py",label="📏 Rules")
            st.page_link("pages/admin/6_Generate_Rota.py",  label="⚙️ Generate")
            st.page_link("pages/admin/7_Edit_Rota.py",      label="✏️ Edit")
            st.page_link("pages/admin/8_Export.py",         label="📥 Export")
            st.page_link("pages/admin/9_Archive.py",        label="🗄️ Archive")

        st.divider()

        # Active period indicator
        active_label = st.session_state.get("active_rota_period_label")
        if active_label:
            st.caption(f"**Active period:**\n{active_label}")
            st.divider()

        if st.button("🚪 Log out", use_container_width=True):
            logout()
