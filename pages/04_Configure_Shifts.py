"""
Admin: Define and manage shift types.
"""
import streamlit as st
from datetime import time
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_current_user
from services.shift_service import list_shifts, create_shift, update_shift, delete_shift

require_login()
render_sidebar()

user = get_current_user()
dept_id = (user.user_metadata or {}).get("department_id", "")

st.title("⏰ Configure Shifts")
st.caption("Define the shift types used in your rotas (e.g. A = Day, B = Night).")
st.divider()

# ------------------------------------------------------------------
# Existing shifts
# ------------------------------------------------------------------
shifts = list_shifts(dept_id)

if shifts:
    st.subheader("Current Shift Definitions")
    for s in shifts:
        we_badge = "🗓 Weekend" if s.get("is_weekend") else ""
        with st.expander(f"**{s['code']}** — {s['name']}  {we_badge}  "
                         f"({s['start_time']} → {s['end_time']})"):
            with st.form(f"edit_shift_{s['id']}"):
                col1, col2 = st.columns(2)
                new_code = col1.text_input("Code", value=s["code"])
                new_name = col2.text_input("Name", value=s["name"])
                col3, col4 = st.columns(2)
                # Parse stored time strings (HH:MM:SS) to time objects
                start_parts = [int(x) for x in s["start_time"].split(":")]
                end_parts = [int(x) for x in s["end_time"].split(":")]
                new_start = col3.time_input(
                    "Start time", value=time(start_parts[0], start_parts[1])
                )
                new_end = col4.time_input(
                    "End time", value=time(end_parts[0], end_parts[1])
                )
                col5, col6 = st.columns(2)
                new_we = col5.checkbox("Weekend shift", value=s.get("is_weekend", False))
                new_target = col6.number_input(
                    "Target per consultant (whole period)",
                    min_value=0, step=1,
                    value=int(s.get("target_per_consultant") or 0),
                )
                save_btn = st.form_submit_button("Save")
            if save_btn:
                update_shift(s["id"], {
                    "code": new_code.strip().upper(),
                    "name": new_name,
                    "start_time": new_start.strftime("%H:%M"),
                    "end_time": new_end.strftime("%H:%M"),
                    "is_weekend": new_we,
                    "target_per_consultant": new_target if new_target > 0 else None,
                })
                st.success("Shift updated.")
                st.rerun()

            if st.button("🗑 Delete shift", key=f"del_shift_{s['id']}"):
                delete_shift(s["id"])
                st.rerun()
else:
    st.info("No shifts defined yet. Add one below.")

st.divider()

# ------------------------------------------------------------------
# Add new shift
# ------------------------------------------------------------------
st.subheader("Add New Shift")

with st.form("add_shift_form"):
    col1, col2 = st.columns(2)
    code = col1.text_input("Shift code", placeholder="e.g. A")
    name = col2.text_input("Shift name", placeholder="e.g. Day Shift")
    col3, col4 = st.columns(2)
    start_time = col3.time_input("Start time", value=time(8, 0))
    end_time = col4.time_input("End time", value=time(20, 0))
    col5, col6 = st.columns(2)
    is_weekend = col5.checkbox("Weekend shift")
    target = col6.number_input(
        "Target per consultant (0 = no target)", min_value=0, step=1, value=0
    )
    add_btn = st.form_submit_button("Add Shift", use_container_width=True)

if add_btn:
    if not code or not name:
        st.warning("Code and name are required.")
    else:
        existing_codes = [s["code"] for s in shifts]
        if code.upper() in existing_codes:
            st.error(f"Shift code '{code.upper()}' already exists.")
        else:
            create_shift(
                dept_id, code, name,
                start_time.strftime("%H:%M"),
                end_time.strftime("%H:%M"),
                is_weekend,
                target if target > 0 else None,
            )
            st.success(f"Shift '{code.upper()}' added.")
            st.rerun()
