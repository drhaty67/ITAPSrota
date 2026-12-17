"""
Admin: Export the rota to Excel.
"""
import streamlit as st
from datetime import date, timedelta
from collections import defaultdict
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from components.rota_grid import render_rota_grid, build_assignment_map
from services.auth_service import get_current_user, get_department_id
from services.dept_service import staff_label
from services.rota_service import get_rota_period, get_assignments
from services.staff_service import list_consultants
from services.shift_service import list_shifts
from services.export_service import generate_excel

require_login()
render_sidebar()

user = get_current_user()
dept_id = get_department_id()
label   = staff_label(dept_id)
active_period_id = st.session_state.get("active_rota_period_id")

st.title("📥 Export Rota")
st.divider()

if not active_period_id:
    st.warning("No active rota period selected.")
    st.stop()

period   = get_rota_period(active_period_id)
consultants = list_consultants(dept_id)
shifts   = list_shifts(dept_id)
assignments = get_assignments(active_period_id)

if not assignments:
    st.warning("No rota data to export. Generate the rota first.")
    st.stop()

st.info(f"**Period:** {period['label']} ({period['start_date']} → {period['end_date']})  |  Status: {period['status'].capitalize()}")

# ------------------------------------------------------------------
# On-screen dashboard (shift count summary)
# ------------------------------------------------------------------
st.subheader("Shift Count Summary")

shift_codes = [s["code"] for s in shifts]
counts: dict[tuple, int] = defaultdict(int)
for a in assignments:
    code = a.get("shift_code")
    if code:
        counts[(a["consultant_id"], code)] += 1

import pandas as pd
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

st.divider()

# ------------------------------------------------------------------
# Rota grid preview
# ------------------------------------------------------------------
amap = build_assignment_map(assignments)
start = date.fromisoformat(period["start_date"])
end   = date.fromisoformat(period["end_date"])
days = []
cur = start
while cur <= end:
    days.append(cur)
    cur += timedelta(days=1)

render_rota_grid(days, consultants, shifts, amap, title="Rota Preview")

st.divider()

# ------------------------------------------------------------------
# Download button
# ------------------------------------------------------------------
st.subheader("Download Excel")

if st.button("Generate Excel File", type="primary", use_container_width=True):
    with st.spinner("Building Excel file…"):
        xlsx_bytes = generate_excel(period, consultants, shifts, assignments)

    filename = f"ITAPSrota_{period['label'].replace(' ', '_')}.xlsx"
    st.download_button(
        label="⬇️ Download Rota Excel",
        data=xlsx_bytes,
        file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )
