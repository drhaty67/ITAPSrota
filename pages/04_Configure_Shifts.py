"""
Admin: Define and manage shift types.

Each shift is either:
  - a single shift: one doctor per day, on weekdays or on weekends
  - a block shift: one doctor covers the whole block (e.g. 7 days Mon–Sun)

Widgets are not wrapped in st.form so the block fields appear as soon as the
toggle is switched on.
"""
import streamlit as st
from datetime import time
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_department_id
from services.dept_service import staff_label_plural
from services.shift_service import list_shifts, create_shift, update_shift, delete_shift
from utils.shift_calendar import expected_block_end_day

require_login()
render_sidebar()

dept_id = get_department_id()
label_pl = staff_label_plural(dept_id)

DAYS_OF_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _parse_time(value: str, default: time) -> time:
    try:
        h, m = [int(x) for x in str(value).split(":")[:2]]
        return time(h, m)
    except Exception:
        return default


def shift_fields(prefix: str, s: dict | None = None) -> dict:
    """Render the shift input widgets and return the values entered."""
    s = s or {}
    c1, c2 = st.columns(2)
    code = c1.text_input("Shift code", value=s.get("code", ""), placeholder="e.g. A", key=f"{prefix}_code")
    name = c2.text_input("Shift name", value=s.get("name", ""), placeholder="e.g. Day Shift", key=f"{prefix}_name")

    c3, c4 = st.columns(2)
    start = c3.time_input("Start time", value=_parse_time(s.get("start_time"), time(8, 0)), key=f"{prefix}_start")
    end = c4.time_input("End time", value=_parse_time(s.get("end_time"), time(20, 0)), key=f"{prefix}_end")

    is_block = st.toggle(
        "Block shift (one doctor covers several consecutive days)",
        value=bool(s.get("is_block", False)),
        key=f"{prefix}_isblock",
    )

    values = {
        "code": code.strip().upper(),
        "name": name.strip(),
        "start_time": start.strftime("%H:%M"),
        "end_time": end.strftime("%H:%M"),
        "is_block": is_block,
        "block_days": None,
        "block_start_day": None,
        "block_end_day": None,
    }

    if is_block:
        b1, b2, b3 = st.columns(3)
        days = b1.number_input(
            "Number of days in block", min_value=2, max_value=7, step=1,
            value=int(s.get("block_days") or 7), key=f"{prefix}_bdays",
        )
        start_day = b2.selectbox(
            "Block starts on", options=list(range(7)),
            index=int(s.get("block_start_day") or 0),
            format_func=lambda x: DAYS_OF_WEEK[x], key=f"{prefix}_bstart",
        )
        end_day = expected_block_end_day(int(start_day), int(days))
        b3.text_input(
            "Block ends on", value=DAYS_OF_WEEK[end_day], disabled=True,
            key=f"{prefix}_bend_{start_day}_{days}",
            help="Worked out from the start day and number of days.",
        )
        includes_weekend = any((int(start_day) + i) % 7 >= 5 for i in range(int(days)))
        values.update({
            "block_days": int(days),
            "block_start_day": int(start_day),
            "block_end_day": end_day,
            "is_weekend": includes_weekend,
        })
    else:
        values["is_weekend"] = st.radio(
            "Runs on", options=[False, True],
            index=1 if s.get("is_weekend") else 0,
            format_func=lambda x: "Weekends (Sat–Sun)" if x else "Weekdays (Mon–Fri)",
            horizontal=True, key=f"{prefix}_we",
        )
    return values


st.title("⏰ Configure Shifts")
st.caption(
    f"Define the shift types for your {label_pl.lower()} rota. Each shift needs exactly one "
    "doctor per day, or one doctor per block for block shifts."
)
st.divider()

shifts = list_shifts(dept_id)

# ------------------------------------------------------------------
# Existing shifts
# ------------------------------------------------------------------
if shifts:
    st.subheader("Current Shift Definitions")
    for s in shifts:
        if s.get("is_block"):
            sd = int(s.get("block_start_day") or 0)
            ed = expected_block_end_day(sd, int(s.get("block_days") or 1))
            kind = f"📦 {s.get('block_days')}-day block, {DAYS_OF_WEEK[sd][:3]}–{DAYS_OF_WEEK[ed][:3]}"
        else:
            kind = "🗓 Weekends" if s.get("is_weekend") else "Weekdays"
        with st.expander(f"**{s['code']}** — {s['name']}  •  {kind}  •  {s['start_time'][:5]}–{s['end_time'][:5]}"):
            vals = shift_fields(f"edit_{s['id']}", s)
            b_save, b_del = st.columns(2)
            if b_save.button("💾 Save", key=f"save_{s['id']}", use_container_width=True):
                if not vals["code"] or not vals["name"]:
                    st.warning("Code and name are required.")
                elif vals["code"] != s["code"] and vals["code"] in [x["code"] for x in shifts]:
                    st.error(f"Shift code '{vals['code']}' already exists.")
                else:
                    update_shift(s["id"], vals)
                    st.success("Shift updated.")
                    st.rerun()
            if b_del.button("🗑 Delete shift", key=f"del_{s['id']}", use_container_width=True):
                delete_shift(s["id"])
                st.rerun()
else:
    st.info("No shifts defined yet. Add one below.")

st.divider()

# ------------------------------------------------------------------
# Add new shift
# ------------------------------------------------------------------
st.subheader("Add New Shift")
new_vals = shift_fields("new")

if st.button("Add Shift", type="primary", use_container_width=True):
    if not new_vals["code"] or not new_vals["name"]:
        st.warning("Code and name are required.")
    elif new_vals["code"] in [s["code"] for s in shifts]:
        st.error(f"Shift code '{new_vals['code']}' already exists.")
    else:
        create_shift(
            dept_id,
            new_vals["code"],
            new_vals["name"],
            new_vals["start_time"],
            new_vals["end_time"],
            new_vals["is_weekend"],
            new_vals["is_block"],
            new_vals["block_days"],
            new_vals["block_start_day"],
            new_vals["block_end_day"],
        )
        for k in [k for k in st.session_state if str(k).startswith("new_")]:
            del st.session_state[k]
        st.success(f"Shift '{new_vals['code']}' added.")
        st.rerun()
