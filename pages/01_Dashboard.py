"""
Admin: Main dashboard.

Shows:
- Current rota period status
- Shift count summary
- Pending access requests
- Quick-links to each workflow step
"""
import streamlit as st
from collections import defaultdict
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_current_user, get_department_id, get_full_name
from services.dept_service import staff_label, staff_label_plural
from services.rota_service import list_rota_periods, get_assignments
from services.staff_service import list_consultants
from services.shift_service import list_shifts
from services.access_service import list_my_requests, list_requests_for_my_department

require_login()
render_sidebar()

user = get_current_user()
full_name = get_full_name() or (user.user_metadata or {}).get("full_name", user.email)
dept_id   = get_department_id()
label     = staff_label(dept_id)

st.title("🏠 Dashboard")
st.caption(f"Welcome back, **{full_name}**")
st.divider()

# ------------------------------------------------------------------
# Active period status
# ------------------------------------------------------------------
periods = list_rota_periods(dept_id)
active_period_id = st.session_state.get("active_rota_period_id")

if not periods:
    st.info("No rota periods yet. Start by creating one on the **Rota Periods** page.")
else:
    if not active_period_id:
        # Auto-select the most recent period
        latest = periods[0]
        st.session_state["active_rota_period_id"] = latest["id"]
        st.session_state["active_rota_period_label"] = latest["label"]
        active_period_id = latest["id"]

    # Find the active period dict
    active_period = next((p for p in periods if p["id"] == active_period_id), periods[0])

    # Status metrics
    st.subheader("Active Rota Period")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Period", active_period["label"])
    col2.metric("Start", active_period["start_date"])
    col3.metric("End",   active_period["end_date"])
    status_colour = "🟢" if active_period["status"] == "finalised" else "📝"
    col4.metric("Status", f"{status_colour} {active_period['status'].capitalize()}")

    # Period selector
    if len(periods) > 1:
        period_options = {p["id"]: f"{p['label']} [{p['status']}]" for p in periods}
        selected = st.selectbox(
            "Switch active period",
            options=list(period_options.keys()),
            format_func=lambda x: period_options[x],
            index=list(period_options.keys()).index(active_period_id),
        )
        if selected != active_period_id:
            st.session_state["active_rota_period_id"] = selected
            st.session_state["active_rota_period_label"] = period_options[selected]
            st.rerun()

    st.divider()

    # ------------------------------------------------------------------
    # Shift count summary
    # ------------------------------------------------------------------
    st.subheader("Shift Count Summary")

    consultants = list_consultants(dept_id)
    shifts = list_shifts(dept_id)
    assignments = get_assignments(active_period_id)

    if assignments and consultants and shifts:
        import pandas as pd
        shift_codes = [s["code"] for s in shifts]
        counts: dict[tuple, int] = defaultdict(int)
        for a in assignments:
            code = a.get("shift_code")
            if code:
                counts[(a["consultant_id"], code)] += 1

        rows = []
        for c in consultants:
            row = {label: c["full_name"]}
            total = 0
            for code in shift_codes:
                cnt = counts.get((c["id"], code), 0)
                row[code] = cnt
                total += cnt
            row["Total"] = total
            rows.append(row)

        df = pd.DataFrame(rows)
        st.dataframe(df, use_container_width=True, hide_index=True)
    elif not assignments:
        st.info("No rota generated yet for this period.")
    else:
        st.info("Configure staff and shifts to see a summary.")

    st.divider()

# ------------------------------------------------------------------
# Access requests panel
# ------------------------------------------------------------------
st.subheader("Access Requests")
col_a, col_b = st.columns(2)

# Outgoing requests (submitted by this admin)
with col_a:
    st.markdown("**My outgoing requests**")
    my_requests = list_my_requests(str(user.id))
    if my_requests:
        for r in my_requests:
            dept_name = (r.get("departments") or {}).get("name", "?")
            status = r["status"]
            icon = {"pending": "🟡", "approved": "🟢", "denied": "🔴", "revoked": "⚫"}.get(status, "")
            st.write(f"{icon} {dept_name} — {status}")
    else:
        st.caption("No requests submitted.")

    st.divider()
    # Submit a new request
    from services.access_service import (
        list_departments_for_access_request,
        submit_access_request,
        list_requests_for_my_department,
    )
    all_depts = list_departments_for_access_request()
    # Exclude own department
    other_depts = [d for d in all_depts if d["id"] != dept_id]
    if other_depts:
        with st.form("request_access_form"):
            target = st.selectbox(
                "Request read access to:",
                options=[d["id"] for d in other_depts],
                format_func=lambda x: next(d["name"] for d in other_depts if d["id"] == x),
            )
            submit_btn = st.form_submit_button("Submit Request")
        if submit_btn:
            submit_access_request(str(user.id), target)
            st.success("Access request submitted.")
            st.rerun()

# Incoming requests (targeting this admin's department)
with col_b:
    st.markdown("**Incoming requests to my department**")
    incoming = list_requests_for_my_department(dept_id)
    if incoming:
        for r in incoming:
            requester = (r.get("admin_profiles") or {}).get("full_name", "?")
            status = r["status"]
            icon = {"pending": "🟡", "approved": "🟢", "denied": "🔴", "revoked": "⚫"}.get(status, "")
            st.write(f"{icon} {requester} — {status}")

            # Allow owning admin to revoke approved access
            if status == "approved":
                from services.access_service import revoke_access
                if st.button("Revoke", key=f"revoke_incoming_{r['id']}"):
                    revoke_access(r["id"], str(user.id))
                    st.rerun()
    else:
        st.caption("No incoming requests.")

st.divider()

# ------------------------------------------------------------------
# Quick-links workflow guide
# ------------------------------------------------------------------
st.subheader("Workflow Quick-Links")

steps = [
    ("📅 Rota Periods",    "pages/02_Setup_Rota.py",       "Create or select a rota period"),
    ("👨‍⚕️ Staff",          "pages/03_Configure_Staff.py",  "Add consultants & leave"),
    ("⏰ Shifts",          "pages/04_Configure_Shifts.py",  "Define shift types"),
    ("📏 Rules",           "pages/05_Configure_Rules.py",   "Set scheduling rules"),
    ("⚙️ Generate",        "pages/06_Generate_Rota.py",     "Auto-generate the rota"),
    ("✏️ Edit",            "pages/07_Edit_Rota.py",          "Adjust & finalise"),
    ("📥 Export",          "pages/08_Export.py",             "Download Excel"),
    ("🗄️ Archive",         "pages/09_Archive.py",            "Archive & redraft"),
]

cols = st.columns(4)
for i, (label, page, caption) in enumerate(steps):
    with cols[i % 4]:
        st.page_link(page, label=label)
        st.caption(caption)
