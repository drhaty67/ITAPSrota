"""
Super-Admin: Manage cross-department access requests.
"""
import streamlit as st
from components.auth_guard import require_role
from components.sidebar import render_sidebar
from services.auth_service import get_current_user
from services.access_service import (
    list_all_requests,
    resolve_access_request,
    revoke_access,
)

require_role("super_admin")
render_sidebar()

user = get_current_user()
user_id = str(user.id)

st.title("🔑 Cross-Department Access Requests")
st.divider()

requests = list_all_requests()

if not requests:
    st.info("No access requests yet.")
    st.stop()

STATUS_ICONS = {
    "pending": "🟡",
    "approved": "🟢",
    "denied": "🔴",
    "revoked": "⚫",
}

# Group by status for clarity
for status_filter, label in [
    ("pending", "⏳ Pending Requests"),
    ("approved", "✅ Approved"),
    ("denied", "❌ Denied"),
    ("revoked", "⚫ Revoked"),
]:
    filtered = [r for r in requests if r["status"] == status_filter]
    if not filtered:
        continue

    st.subheader(label)
    for r in filtered:
        requester_name = (r.get("admin_profiles") or {}).get("full_name", r["requesting_admin_id"])
        target_dept = (r.get("departments") or {}).get("name", r["target_department_id"])
        icon = STATUS_ICONS[r["status"]]
        requested_at = str(r.get("requested_at", ""))[:10]

        with st.expander(f"{icon} {requester_name} → {target_dept}  ({requested_at})"):
            col1, col2 = st.columns(2)
            col1.write(f"**Requester:** {requester_name}")
            col1.write(f"**Target department:** {target_dept}")
            col2.write(f"**Status:** {r['status'].capitalize()}")
            col2.write(f"**Requested:** {requested_at}")

            if r["status"] == "pending":
                btn_col1, btn_col2 = st.columns(2)
                if btn_col1.button("✅ Approve", key=f"approve_{r['id']}"):
                    resolve_access_request(r["id"], user_id, "approved")
                    st.success("Access approved.")
                    st.rerun()
                if btn_col2.button("❌ Deny", key=f"deny_{r['id']}"):
                    resolve_access_request(r["id"], user_id, "denied")
                    st.warning("Access denied.")
                    st.rerun()

            elif r["status"] == "approved":
                if st.button("⚫ Revoke access", key=f"revoke_{r['id']}"):
                    revoke_access(r["id"], user_id)
                    st.warning("Access revoked.")
                    st.rerun()
