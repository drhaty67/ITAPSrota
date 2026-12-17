"""
Admin: Define and manage shift types.

Each shift can be a single shift or a block of consecutive days.
Block shifts specify: number of days, which day of week the block starts,
and which day it ends (e.g. a 7-day block Mon–Sun).

Shift targets (how many of each shift per person) are configured in
Configure Rules, alongside the other scheduling constraints.
"""
import streamlit as st
from datetime import time
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_current_user, get_department_id
from services.dept_service import staff_label_plural
from services.shift_service import list_shifts, create_shift, update_shift, delete_shift

require_login()
render_sidebar()

user = get_current_user()
dept_id = get_department_id()
label_pl = staff_label_plural(dept_id)

DAYS_OF_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

st.title("⏰ Configure Shifts")
st.caption(
    f"Define the shift types for your {label_pl.lower()} rota. "
    "Each shift can be a **single day** or a **block of consecutive days**."
)
st.divider()

# ------------------------------------------------------------------
# Existing shifts
# ------------------------------------------------------------------
shifts = list_shifts(dept_id)

if shifts:
    st.subheader("Current Shift Definitions")
    for s in shifts:
        we_badge    = "🗓 Weekend" if s.get("is_weekend") else ""
        block_badge = f"📦 Block ({s.get('block_days')} days)" if s.get("is_block") else ""
        with st.expander(
            f"**{s['code']}** — {s['name']}  "
            f"{we_badge}  {block_badge}  "
            f"({s['start_time']} → {s['end_time']})"
        ):
            with st.form(f"edit_shift_{s['id']}"):
                col1, col2 = st.columns(2)
                new_code = col1.text_input("Code", value=s["code"])
                new_name = col2.text_input("Name", value=s["name"])

                col3, col4 = st.columns(2)
                start_parts = [int(x) for x in s["start_time"].split(":")]
                end_parts   = [int(x) for x in s["end_time"].split(":")]
                new_start = col3.time_input(
                    "Start time", value=time(start_parts[0], start_parts[1])
                )
                new_end = col4.time_input(
                    "End time", value=time(end_parts[0], end_parts[1])
                )

                new_we = st.checkbox("Weekend shift", value=s.get("is_weekend", False))

                st.markdown("**Shift type**")
                new_is_block = st.toggle(
                    "This is a block shift (consecutive days)",
                    value=bool(s.get("is_block", False)),
                )

                new_block_days  = None
                new_block_start = None
                new_block_end   = None

                if new_is_block:
                    bc1, bc2, bc3 = st.columns(3)
                    new_block_days = bc1.number_input(
                        "Number of days in block",
                        min_value=2, max_value=14, step=1,
                        value=int(s.get("block_days") or 2),
                    )
                    start_day_val = int(s.get("block_start_day") or 0)
                    end_day_val   = int(s.get("block_end_day")   or 6)
                    new_block_start = bc2.selectbox(
                        "Block starts on",
                        options=list(range(7)),
                        index=start_day_val,
                        format_func=lambda x: DAYS_OF_WEEK[x],
                    )
                    new_block_end = bc3.selectbox(
                        "Block ends on",
                        options=list(range(7)),
                        index=end_day_val,
                        format_func=lambda x: DAYS_OF_WEEK[x],
                    )

                save_btn = st.form_submit_button("Save")

            if save_btn:
                update_shift(s["id"], {
                    "code": new_code.strip().upper(),
                    "name": new_name,
                    "start_time": new_start.strftime("%H:%M"),
                    "end_time": new_end.strftime("%H:%M"),
                    "is_weekend": new_we,
                    "is_block": new_is_block,
                    "block_days": int(new_block_days) if new_is_block else None,
                    "block_start_day": int(new_block_start) if new_is_block else None,
                    "block_end_day": int(new_block_end) if new_is_block else None,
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
    start_time_val = col3.time_input("Start time", value=time(8, 0))
    end_time_val   = col4.time_input("End time",   value=time(20, 0))

    is_weekend = st.checkbox("Weekend shift")

    st.markdown("**Shift type**")
    is_block = st.toggle("This is a block shift (consecutive days)", value=False)

    block_days_val  = None
    block_start_val = None
    block_end_val   = None

    if is_block:
        nb1, nb2, nb3 = st.columns(3)
        block_days_val  = nb1.number_input("Number of days in block", min_value=2, max_value=14, step=1, value=7)
        block_start_val = nb2.selectbox("Block starts on", options=list(range(7)),
                                        format_func=lambda x: DAYS_OF_WEEK[x])
        block_end_val   = nb3.selectbox("Block ends on", options=list(range(7)), index=6,
                                        format_func=lambda x: DAYS_OF_WEEK[x])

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
                start_time_val.strftime("%H:%M"),
                end_time_val.strftime("%H:%M"),
                is_weekend,
                is_block,
                int(block_days_val) if is_block else None,
                int(block_start_val) if is_block else None,
                int(block_end_val)   if is_block else None,
            )
            st.success(f"Shift '{code.upper()}' added.")
            st.rerun()
