"""
Admin: Generate the rota automatically.
"""
import streamlit as st
from datetime import date, timedelta
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from components.rota_grid import render_rota_grid, build_assignment_map
from services.auth_service import get_current_user, get_department_id
from services.dept_service import staff_label_plural
from services.rota_service import get_rota_period, delete_assignments, bulk_upsert_assignments
from services.staff_service import list_consultants, list_all_leave_for_period, list_fixed_shifts
from services.shift_service import list_shifts, list_shift_targets
from services.rule_service import list_rules
from services.algorithm_service import generate_rota

require_login()
render_sidebar()

user = get_current_user()
dept_id  = get_department_id()
label_pl = staff_label_plural(dept_id)
active_period_id = st.session_state.get("active_rota_period_id")

st.title("⚙️ Generate Rota")
st.divider()

if not active_period_id:
    st.warning("No active rota period. Go to **Rota Periods** and select a period first.")
    st.stop()

period = get_rota_period(active_period_id)

if period["status"] == "finalised":
    st.error("This rota has been finalised. Use **Archive & Redraft** to start a new draft.")
    st.stop()

st.info(f"**Period:** {period['label']} ({period['start_date']} → {period['end_date']})")

consultants = list_consultants(dept_id)
shifts = list_shifts(dept_id)
rules = list_rules(dept_id)

if not consultants:
    st.warning(f"No {label_pl.lower()} configured. Go to **Configure Staff** first.")
    st.stop()
if not shifts:
    st.warning("No shifts configured. Go to **Configure Shifts** first.")
    st.stop()

# Pre-flight summary
col1, col2, col3 = st.columns(3)
col1.metric(label_pl, len(consultants))
col2.metric("Shift types", len(shifts))
col3.metric("Rules", len(rules))

st.divider()

generate_btn = st.button(
    "🚀 Generate Rota",
    use_container_width=True,
    type="primary",
    help="This will replace any existing draft assignments for this period.",
)

if generate_btn:
    with st.spinner("Generating rota — this may take a few seconds…"):
        leave_entries = list_all_leave_for_period(active_period_id)
        fixed_shifts_data = list_fixed_shifts(active_period_id)
        shift_targets = list_shift_targets(dept_id)
        assignments, penalty, gen_warnings = generate_rota(
            period, consultants, shifts, rules, leave_entries, fixed_shifts_data, shift_targets
        )
        delete_assignments(active_period_id)
        bulk_upsert_assignments(assignments)

    # Keep the result across the rerun so it can be shown below
    st.session_state["gen_result"] = {"penalty": penalty, "warnings": gen_warnings}
    st.rerun()

gen_result = st.session_state.pop("gen_result", None)
if gen_result:
    if not gen_result["warnings"] and gen_result["penalty"] == 0:
        st.success("✅ Rota generated. Every shift is covered and no rules are broken.")
    else:
        if gen_result["penalty"]:
            st.warning(
                f"Rota generated with a soft-rule penalty of **{gen_result['penalty']}** "
                "(some hardness 1–2 rules could not be met)."
            )
        if gen_result["warnings"]:
            with st.expander(f"⚠️ {len(gen_result['warnings'])} issue(s) to review", expanded=True):
                for w in gen_result["warnings"]:
                    st.write(f"- {w}")

# ------------------------------------------------------------------
# Display the current draft if it exists
# ------------------------------------------------------------------
from services.rota_service import get_assignments

assignments_raw = get_assignments(active_period_id)
if assignments_raw:
    amap = build_assignment_map(assignments_raw)
    start = date.fromisoformat(period["start_date"])
    end = date.fromisoformat(period["end_date"])
    days = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)

    render_rota_grid(days, consultants, shifts, amap, title="Current Draft Rota")

    st.divider()
    st.caption("Go to **Edit Rota** to adjust individual assignments or finalise.")
else:
    st.info("No rota generated yet. Click **Generate Rota** above.")
