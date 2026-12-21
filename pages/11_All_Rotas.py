"""
Super-Admin: View all departments and their rotas.
"""
import streamlit as st
from datetime import date, timedelta
from components.auth_guard import require_role
from components.sidebar import render_sidebar
from components.rota_grid import render_rota_grid, build_assignment_map
from services.supabase_client import get_admin_client
from services.rota_service import get_rota_period, get_assignments
from services.staff_service import list_consultants

require_role("super_admin")
render_sidebar()

st.title("🌐 All Departments — Rotas")
st.divider()

# Fetch all departments using service-role client for full visibility
admin_client = get_admin_client()
departments = admin_client.table("departments").select("id, name").order("name").execute().data or []

if not departments:
    st.info("No departments created yet.")
    st.stop()

dept_names = {d["id"]: d["name"] for d in departments}
selected_dept = st.selectbox(
    "Select department",
    options=[d["id"] for d in departments],
    format_func=lambda x: dept_names[x],
)

if not selected_dept:
    st.stop()

st.subheader(f"📋 Rotas — {dept_names[selected_dept]}")

# Fetch rota periods for the selected department
periods = admin_client.table("rota_periods").select("*").eq(
    "department_id", selected_dept
).order("start_date", desc=True).execute().data or []

if not periods:
    st.info("No rota periods for this department.")
    st.stop()

selected_period_id = st.selectbox(
    "Select rota period",
    options=[p["id"] for p in periods],
    format_func=lambda x: next(
        (f"{p['label']} ({p['start_date']} → {p['end_date']}) [{p['status']}]"
         for p in periods if p["id"] == x), x
    ),
)

if not selected_period_id:
    st.stop()

period = next(p for p in periods if p["id"] == selected_period_id)
consultants = list_consultants(selected_dept)
assignments = get_assignments(selected_period_id)

if not assignments:
    st.info("No assignments generated for this period.")
    st.stop()

amap = build_assignment_map(assignments)
start = date.fromisoformat(period["start_date"])
end   = date.fromisoformat(period["end_date"])
days = []
cur = start
while cur <= end:
    days.append(cur)
    cur += timedelta(days=1)

render_rota_grid(days, consultants, shifts, amap, title=f"{period['label']} — Read-only view")

st.divider()

# Download option
from services.shift_service import list_shifts
from services.export_service import generate_excel

shifts = list_shifts(selected_dept)
if shifts and consultants:
    if st.button("⬇️ Export this rota to Excel"):
        xlsx = generate_excel(period, consultants, shifts, assignments)
        st.download_button(
            label="Download",
            data=xlsx,
            file_name=f"ITAPSrota_{period['label'].replace(' ','_')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
