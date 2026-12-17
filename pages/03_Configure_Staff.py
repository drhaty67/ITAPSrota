"""
Admin: Configure staff and their leave.
Staff type (Consultants vs Resident Doctors) is set here and determines
the label used throughout the rota.
"""
import streamlit as st
from datetime import date
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_current_user, get_department_id
from services.dept_service import get_staff_type, set_staff_type, staff_label, staff_label_plural
from services.staff_service import (
    list_consultants,
    create_consultant,
    update_consultant,
    deactivate_consultant,
    list_leave,
    add_leave,
    delete_leave,
    upsert_fixed_shift,
    list_fixed_shifts,
    delete_fixed_shift,
)
from services.shift_service import list_shifts
from services.rota_service import get_rota_period

require_login()
render_sidebar()

user = get_current_user()
dept_id = get_department_id()
active_period_id = st.session_state.get("active_rota_period_id")

# ------------------------------------------------------------------
# Staff type selector — shown prominently at the top
# ------------------------------------------------------------------
st.title("👨‍⚕️ Configure Staff")
st.divider()

current_type = get_staff_type(dept_id)
st.subheader("Staff Type")
st.caption("Choose whether this rota is for Consultants or Resident Doctors. "
           "This label will be used throughout the rota.")

col_type, _ = st.columns([2, 3])
new_type = col_type.radio(
    "This rota is for:",
    options=["consultant", "resident"],
    format_func=lambda x: "Consultants" if x == "consultant" else "Resident Doctors",
    index=0 if current_type == "consultant" else 1,
    horizontal=True,
)
if new_type != current_type:
    set_staff_type(dept_id, new_type)
    st.success(f"Staff type updated to **{'Consultants' if new_type == 'consultant' else 'Resident Doctors'}**.")
    st.rerun()

label     = staff_label(dept_id)        # "Consultant" or "Resident Doctor"
label_pl  = staff_label_plural(dept_id) # "Consultants" or "Resident Doctors"

st.divider()

# ------------------------------------------------------------------
# Require active period for leave / fixed shifts
# ------------------------------------------------------------------
if not active_period_id:
    st.warning("No active rota period selected. Go to **Rota Periods** and select a period to manage leave and fixed shifts.")
    period = None
else:
    period = get_rota_period(active_period_id)
    st.info(f"**Active period:** {period['label']} ({period['start_date']} → {period['end_date']})")

# ------------------------------------------------------------------
# Existing staff
# ------------------------------------------------------------------
consultants = list_consultants(dept_id)

if consultants:
    st.subheader(label_pl)
    for c in consultants:
        with st.expander(f"🩺 {c['full_name']}  •  WTE {c['wte']}"):

            # Edit basic details
            with st.form(f"edit_consultant_{c['id']}"):
                col1, col2 = st.columns(2)
                new_name = col1.text_input("Full name", value=c["full_name"])
                # WTE 0.1 – 2.0 in steps of 0.1
                wte_options = [round(x * 0.1, 1) for x in range(1, 21)]  # 0.1 … 2.0
                current_wte = round(float(c["wte"]), 1)
                wte_index = wte_options.index(current_wte) if current_wte in wte_options else 9
                new_wte = col2.selectbox(
                    "WTE", options=wte_options, index=wte_index,
                    format_func=lambda x: f"{x:.1f}",
                    key=f"wte_{c['id']}",
                )
                new_instructions = st.text_area(
                    "Special instructions", value=c.get("special_instructions") or ""
                )
                new_no_we = st.checkbox("No weekends", value=c.get("no_weekends", False))
                save_btn = st.form_submit_button("Save changes")
            if save_btn:
                update_consultant(c["id"], {
                    "full_name": new_name,
                    "wte": new_wte,
                    "special_instructions": new_instructions or None,
                    "no_weekends": new_no_we,
                })
                st.success("Saved.")
                st.rerun()

            if period:
                # Leave entries
                st.markdown("**Leave in this period**")
                leave_entries = list_leave(c["id"], active_period_id)
                if leave_entries:
                    for le in leave_entries:
                        col_a, col_b = st.columns([3, 1])
                        col_a.write(f"{le['leave_date']}  —  {le['leave_type'].replace('_', ' ').title()}")
                        if col_b.button("Remove", key=f"rm_leave_{le['id']}"):
                            delete_leave(le["id"])
                            st.rerun()
                else:
                    st.caption("No leave recorded.")

                with st.form(f"add_leave_{c['id']}"):
                    col_x, col_y = st.columns(2)
                    leave_type = col_x.selectbox(
                        "Leave type",
                        options=["annual", "study", "not_on_call"],
                        format_func=lambda x: x.replace("_", " ").title(),
                        key=f"lt_{c['id']}",
                    )
                    leave_date = col_y.date_input(
                        "Date",
                        min_value=date.fromisoformat(period["start_date"]),
                        max_value=date.fromisoformat(period["end_date"]),
                        key=f"ld_{c['id']}",
                    )
                    add_leave_btn = st.form_submit_button("Add leave date")
                if add_leave_btn:
                    add_leave(c["id"], active_period_id, leave_type, leave_date.isoformat())
                    st.success("Leave added.")
                    st.rerun()

                # Fixed / preference shifts
                st.markdown("**Fixed / Preference Shifts**")
                shifts = list_shifts(dept_id)
                shift_codes = [s["code"] for s in shifts] if shifts else []
                fixed = [fs for fs in list_fixed_shifts(active_period_id)
                         if fs["consultant_id"] == c["id"]]
                if fixed:
                    for fs in fixed:
                        col_a, col_b = st.columns([3, 1])
                        kind = "Fixed" if fs["is_fixed"] else "Preference"
                        col_a.write(f"{fs['shift_date']}  —  {fs['shift_code']}  ({kind})")
                        if col_b.button("Remove", key=f"rm_fs_{fs['id']}"):
                            delete_fixed_shift(fs["id"])
                            st.rerun()
                else:
                    st.caption("No fixed/preference shifts.")

                if shift_codes:
                    with st.form(f"add_fixed_{c['id']}"):
                        col_p, col_q, col_r = st.columns(3)
                        fs_code = col_p.selectbox("Shift code", options=shift_codes,
                                                   key=f"fsc_{c['id']}")
                        fs_date = col_q.date_input(
                            "Date",
                            min_value=date.fromisoformat(period["start_date"]),
                            max_value=date.fromisoformat(period["end_date"]),
                            key=f"fsd_{c['id']}",
                        )
                        fs_fixed = col_r.selectbox(
                            "Type", options=[True, False],
                            format_func=lambda x: "Fixed (must)" if x else "Preference (try)",
                            key=f"fsf_{c['id']}",
                        )
                        add_fs_btn = st.form_submit_button("Add")
                    if add_fs_btn:
                        upsert_fixed_shift(c["id"], active_period_id,
                                           fs_date.isoformat(), fs_code, fs_fixed)
                        st.success("Added.")
                        st.rerun()

            # Remove
            if st.button(f"🗑 Remove {label} from rota", key=f"deact_{c['id']}"):
                deactivate_consultant(c["id"])
                st.rerun()
else:
    st.info(f"No {label_pl.lower()} yet. Add one below.")

st.divider()

# ------------------------------------------------------------------
# Add new staff member
# ------------------------------------------------------------------
st.subheader(f"Add New {label}")

with st.form("add_consultant_form"):
    col1, col2 = st.columns(2)
    new_name = col1.text_input("Full name")
    wte_options = [round(x * 0.1, 1) for x in range(1, 21)]
    new_wte = col2.selectbox(
        "WTE", options=wte_options, index=9,   # default 1.0
        format_func=lambda x: f"{x:.1f}",
    )
    new_instructions = st.text_area("Special instructions (optional)")
    new_no_we = st.checkbox("No weekends")
    add_btn = st.form_submit_button(f"Add {label}", use_container_width=True)

if add_btn:
    if not new_name:
        st.warning(f"Please enter the {label.lower()}'s full name.")
    else:
        create_consultant(dept_id, new_name, new_wte, new_instructions or None, new_no_we)
        st.success(f"{new_name} added.")
        st.rerun()
