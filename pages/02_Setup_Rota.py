"""
Admin: Set up / manage rota periods.
"""
import streamlit as st
from datetime import date, timedelta
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_current_user
from services.rota_service import (
    list_rota_periods,
    create_rota_period,
    delete_rota_period,
    get_rota_period,
)

require_login()
render_sidebar()

user = get_current_user()
dept_id = (user.user_metadata or {}).get("department_id", "")

st.title("📅 Rota Periods")
st.caption("Define the time window for each rota. Each period can be drafted, generated, and finalised independently.")
st.divider()

# ------------------------------------------------------------------
# Existing periods
# ------------------------------------------------------------------
periods = list_rota_periods(dept_id)

if periods:
    st.subheader("Existing Rota Periods")
    for p in periods:
        status_icon = "✅" if p["status"] == "finalised" else "📝"
        with st.expander(f"{status_icon} {p['label']}  ({p['start_date']} → {p['end_date']})"):
            col1, col2, col3 = st.columns(3)
            col1.metric("Status", p["status"].capitalize())
            col2.metric("Start", p["start_date"])
            col3.metric("End", p["end_date"])

            # Set as active period for navigation
            if st.button("Work on this period", key=f"select_{p['id']}"):
                st.session_state["active_rota_period_id"] = p["id"]
                st.session_state["active_rota_period_label"] = p["label"]
                st.success(f"Active period set to: {p['label']}")

            # Delete only draft periods
            if p["status"] == "draft":
                if st.button("🗑 Delete this draft", key=f"del_{p['id']}"):
                    delete_rota_period(p["id"])
                    st.rerun()
else:
    st.info("No rota periods yet. Create one below.")

# Show currently selected period
active_id = st.session_state.get("active_rota_period_id")
if active_id:
    st.success(f"**Active period:** {st.session_state.get('active_rota_period_label', active_id)}")

st.divider()

# ------------------------------------------------------------------
# Create new period
# ------------------------------------------------------------------
st.subheader("Create New Rota Period")

with st.form("new_rota_period_form"):
    label = st.text_input("Period label", placeholder="e.g. Winter 2027")
    col_a, col_b = st.columns(2)
    start = col_a.date_input("Start date", value=date.today())
    end = col_b.date_input("End date", value=date.today() + timedelta(weeks=13))
    create_btn = st.form_submit_button("Create Period", use_container_width=True)

if create_btn:
    if not label:
        st.warning("Please enter a label for the rota period.")
    elif end <= start:
        st.warning("End date must be after start date.")
    else:
        with st.spinner("Creating rota period…"):
            new_period = create_rota_period(
                dept_id, label, start.isoformat(), end.isoformat()
            )
        st.session_state["active_rota_period_id"] = new_period["id"]
        st.session_state["active_rota_period_label"] = new_period["label"]
        st.success(f"Rota period '{label}' created and set as active.")
        st.rerun()
