"""
Admin: Archive finalised rotas and initiate redraft.
"""
import streamlit as st
from datetime import date, timedelta
import json
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from components.rota_grid import render_rota_grid
from services.auth_service import get_current_user, get_department_id
from services.rota_service import get_rota_period
from services.archive_service import archive_and_redraft, list_archives, get_archive
from services.staff_service import list_consultants

require_login()
render_sidebar()

user = get_current_user()
dept_id = get_department_id()
active_period_id = st.session_state.get("active_rota_period_id")

st.title("🗄️ Archive & Redraft")
st.divider()

# ------------------------------------------------------------------
# Redraft section — only for finalised periods
# ------------------------------------------------------------------
st.subheader("Initiate Redraft")

if not active_period_id:
    st.info("No active rota period selected.")
else:
    period = get_rota_period(active_period_id)
    if period["status"] != "finalised":
        st.info(
            f"The active period **{period['label']}** is not yet finalised. "
            "Finalise it on the **Edit Rota** page before archiving."
        )
    else:
        st.warning(
            f"⚠️ You are about to archive **{period['label']}** and create a new draft rota. "
            "The archived rota will be preserved and viewable below."
        )
        with st.form("redraft_form"):
            new_label = st.text_input(
                "New rota period label", placeholder="e.g. Spring 2027"
            )
            col_a, col_b = st.columns(2)
            new_start = col_a.date_input(
                "New start date", value=date.fromisoformat(period["end_date"]) + timedelta(days=1)
            )
            new_end = col_b.date_input(
                "New end date",
                value=date.fromisoformat(period["end_date"]) + timedelta(weeks=13),
            )
            redraft_btn = st.form_submit_button("Archive & Create New Draft", type="primary")

        if redraft_btn:
            if not new_label:
                st.warning("Please enter a label for the new rota period.")
            elif new_end <= new_start:
                st.warning("End date must be after start date.")
            else:
                with st.spinner("Archiving rota and creating new draft…"):
                    new_period = archive_and_redraft(
                        active_period_id,
                        new_label,
                        new_start.isoformat(),
                        new_end.isoformat(),
                    )
                st.session_state["active_rota_period_id"] = new_period["id"]
                st.session_state["active_rota_period_label"] = new_period["label"]
                st.success(
                    f"✅ Rota archived. New draft period **{new_label}** created. "
                    "It has been set as the active period. Configure leave and generate a new rota."
                )
                st.rerun()

st.divider()

# ------------------------------------------------------------------
# Archived rotas list
# ------------------------------------------------------------------
st.subheader("Archived Rotas")

archives = list_archives(dept_id)

if not archives:
    st.info("No archived rotas yet.")
else:
    for arch in archives:
        archived_at = str(arch.get("archived_at", ""))[:10]
        with st.expander(f"📦 {arch['label']}  —  archived {archived_at}"):
            if st.button("View this archived rota", key=f"view_{arch['id']}"):
                st.session_state["viewing_archive_id"] = arch["id"]
                st.rerun()

# ------------------------------------------------------------------
# View an archived rota
# ------------------------------------------------------------------
viewing_id = st.session_state.get("viewing_archive_id")
if viewing_id:
    archive = get_archive(viewing_id)
    if archive:
        st.divider()
        st.subheader(f"📖 Viewing: {archive['label']}")

        snapshot = archive["snapshot_json"]
        archived_period = snapshot.get("period", {})
        archived_consultants = snapshot.get("consultants", [])
        archived_assignments = snapshot.get("assignments", [])

        st.info(
            f"Period: {archived_period.get('start_date')} → {archived_period.get('end_date')}"
        )

        if archived_assignments and archived_consultants:
            # Reconstruct assignment map
            from components.rota_grid import build_assignment_map
            amap = build_assignment_map(archived_assignments)
            start = date.fromisoformat(archived_period["start_date"])
            end = date.fromisoformat(archived_period["end_date"])
            days = []
            cur = start
            while cur <= end:
                days.append(cur)
                cur += timedelta(days=1)
            render_rota_grid(days, archived_consultants, archived_shifts, amap, title="Archived Rota")
        else:
            st.info("No assignment data in this archive.")

        # Export archived rota
        from services.shift_service import list_shifts as _ls
        from services.export_service import generate_excel
        archived_shifts = snapshot.get("shifts", [])
        if archived_assignments and archived_consultants and archived_shifts:
            if st.button("⬇️ Download Archived Excel", key=f"dl_{viewing_id}"):
                xlsx = generate_excel(
                    archived_period, archived_consultants, archived_shifts, archived_assignments
                )
                filename = f"Archive_{archive['label'].replace(' ','_')}.xlsx"
                st.download_button(
                    label="Download",
                    data=xlsx,
                    file_name=filename,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )

        if st.button("Close view", key="close_archive"):
            del st.session_state["viewing_archive_id"]
            st.rerun()
