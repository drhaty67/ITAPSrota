"""
Admin: Edit rota assignments and finalise.

Renders an interactive grid: each row is a date, each cell is a dropdown.
Rule violations are highlighted in real time.
"""
import streamlit as st
from datetime import date, timedelta
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_current_user, get_department_id
from services.dept_service import staff_label_plural
from services.rota_service import (
    get_rota_period,
    get_assignments,
    upsert_assignment,
    finalise_rota_period,
)
from services.staff_service import list_consultants
from services.shift_service import list_shifts
from services.rule_service import list_rules
from services.algorithm_service import validate_assignment
from components.rota_grid import build_assignment_map

require_login()
render_sidebar()

user = get_current_user()
dept_id  = get_department_id()
label_pl = staff_label_plural(dept_id)
active_period_id = st.session_state.get("active_rota_period_id")

st.title("✏️ Edit Rota")
st.divider()

if not active_period_id:
    st.warning("No active rota period. Go to **Rota Periods** and select a period first.")
    st.stop()

period = get_rota_period(active_period_id)
if period["status"] == "finalised":
    st.error("This rota is finalised and cannot be edited. Use **Archive & Redraft** to start a new draft.")
    st.stop()

consultants = list_consultants(dept_id)
shifts = list_shifts(dept_id)
rules = list_rules(dept_id)
no_weekends_map  = {c["id"]: c.get("no_weekends", False) for c in consultants}
shift_day_type   = {s["code"]: bool(s.get("is_weekend", False)) for s in shifts}

if not consultants or not shifts:
    st.warning(f"Please configure {label_pl.lower()} and shifts before editing.")
    st.stop()

assignments_raw = get_assignments(active_period_id)
if not assignments_raw:
    st.warning("No rota generated yet. Go to **Generate Rota** first.")
    st.stop()

amap = build_assignment_map(assignments_raw)

# Shift code options split by day type — built per row in the loop
weekday_options = ["(off)"] + [s["code"] for s in shifts if not s.get("is_weekend")]
weekend_options = ["(off)"] + [s["code"] for s in shifts if s.get("is_weekend")]

start = date.fromisoformat(period["start_date"])
end = date.fromisoformat(period["end_date"])
days = []
cur = start
while cur <= end:
    days.append(cur)
    cur += timedelta(days=1)

st.info(f"**Period:** {period['label']} ({period['start_date']} → {period['end_date']})")

# ------------------------------------------------------------------
# Violation summary panel
# ------------------------------------------------------------------
all_violations = []
for (cid, d), code in amap.items():
    no_we = no_weekends_map.get(cid, False)
    viols = validate_assignment(amap, cid, d, code, rules, no_we, shift_day_type)
    for v in viols:
        all_violations.append((cid, d, code, v))

if all_violations:
    with st.expander(f"⚠️ {len(all_violations)} rule violation(s) detected — click to review", expanded=False):
        c_name_map = {c["id"]: c["full_name"] for c in consultants}
        for cid, d, code, v in all_violations:
            st.write(
                f"- **{c_name_map.get(cid,'?')}** on {d} (shift {code}): "
                f"{v['rule']['description']} "
                f"[hardness {v['rule']['hardness']}]"
            )
else:
    st.success("✅ No rule violations in the current draft.")

st.divider()

# ------------------------------------------------------------------
# Editable grid — rendered as Streamlit widgets in a scrollable area
# ------------------------------------------------------------------
st.subheader("Edit Assignments")
st.caption("Change individual cells below. Each save immediately updates the database.")

c_name_map = {c["id"]: c["full_name"] for c in consultants}
consultant_list = consultants  # preserves order

for d in days:
    is_we = d.weekday() >= 5
    day_label = d.strftime("%A %d %b %Y")
    bg_colour = "#FFF3E0" if is_we else "#F9F9F9"
    # Only offer shifts appropriate to the day type
    day_shift_options = weekend_options if is_we else weekday_options

    with st.container():
        st.markdown(
            f'<div style="background:{bg_colour};padding:4px 8px;'
            f'border-radius:4px;font-weight:{"bold" if is_we else "normal"};">'
            f'{"🗓 " if is_we else ""}{day_label}</div>',
            unsafe_allow_html=True,
        )
        cols = st.columns(len(consultant_list))
        for i, c in enumerate(consultant_list):
            current_code = amap.get((c["id"], d))
            option_index = (
                day_shift_options.index(current_code)
                if current_code in day_shift_options
                else 0
            )
            # Check violations for this cell
            no_we = no_weekends_map.get(c["id"], False)
            cell_violations = validate_assignment(amap, c["id"], d, current_code, rules, no_we, shift_day_type)
            label_suffix = " ⚠️" if cell_violations else ""

            new_code = cols[i].selectbox(
                f"{c['full_name']}{label_suffix}",
                options=day_shift_options,
                index=option_index,
                key=f"cell_{c['id']}_{d.isoformat()}",
                label_visibility="collapsed" if i > 0 else "visible",
            )

            if new_code != (current_code or "(off)"):
                actual_code = None if new_code == "(off)" else new_code
                upsert_assignment(
                    active_period_id, c["id"], d.isoformat(),
                    actual_code, is_manual_edit=True
                )
                amap[(c["id"], d)] = actual_code
                st.rerun()

st.divider()

# ------------------------------------------------------------------
# Finalise
# ------------------------------------------------------------------
st.subheader("Finalise Rota")

hard_violations = [v for _, _, _, v in all_violations if v["rule"]["hardness"] == 3]

if hard_violations:
    st.error(
        f"⛔ Cannot finalise: {len(hard_violations)} absolute (hardness-3) rule violation(s) remain. "
        "Please resolve them before finalising."
    )
else:
    if st.button("✅ Finalise Rota", type="primary", use_container_width=True):
        finalise_rota_period(active_period_id)
        st.success("Rota finalised! 🎉 You can now export it from the **Export** page.")
        st.balloons()
        st.rerun()
