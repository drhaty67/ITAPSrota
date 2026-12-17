"""
Admin: Define rota scheduling rules.
"""
import streamlit as st
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_current_user
from services.rule_service import list_rules, create_rule, update_rule, delete_rule
from services.shift_service import list_shifts

require_login()
render_sidebar()

user = get_current_user()
dept_id = (user.user_metadata or {}).get("department_id", "")

st.title("📏 Configure Rota Rules")
st.caption(
    "Rules constrain the scheduling algorithm. "
    "**Hardness 3 = absolute** (never violated), "
    "**2 = mildly hard** (avoided if possible), "
    "**1 = soft** (best effort)."
)
st.divider()

shifts = list_shifts(dept_id)
shift_codes = [s["code"] for s in shifts]
shift_code_options = ["(any)"] + shift_codes

HARDNESS_LABELS = {3: "3 — Absolute (never violated)", 2: "2 — Mildly hard", 1: "1 — Soft (best effort)"}

# ------------------------------------------------------------------
# Existing rules
# ------------------------------------------------------------------
rules = list_rules(dept_id)

if rules:
    st.subheader("Current Rules")
    for r in rules:
        badge = {3: "🔴", 2: "🟡", 1: "🟢"}[r["hardness"]]
        with st.expander(f"{badge} [{r['hardness']}] {r['description']}"):
            with st.form(f"edit_rule_{r['id']}"):
                new_desc = st.text_input("Description", value=r["description"])
                col1, col2, col3 = st.columns(3)
                pre_idx = shift_code_options.index(r["preceding_shift_code"] or "(any)")
                fol_idx = shift_code_options.index(r["following_shift_code"] or "(any)")
                new_pre = col1.selectbox(
                    "Preceding shift", options=shift_code_options, index=pre_idx, key=f"pre_{r['id']}"
                )
                new_fol = col2.selectbox(
                    "Following shift (must NOT follow)", options=shift_code_options, index=fol_idx, key=f"fol_{r['id']}"
                )
                new_hard = col3.selectbox(
                    "Hardness",
                    options=[3, 2, 1],
                    index=[3, 2, 1].index(r["hardness"]),
                    format_func=lambda x: HARDNESS_LABELS[x],
                    key=f"hard_{r['id']}",
                )
                save_btn = st.form_submit_button("Save")
            if save_btn:
                update_rule(r["id"], {
                    "description": new_desc,
                    "preceding_shift_code": None if new_pre == "(any)" else new_pre,
                    "following_shift_code": None if new_fol == "(any)" else new_fol,
                    "hardness": new_hard,
                })
                st.success("Rule updated.")
                st.rerun()

            if st.button("🗑 Delete rule", key=f"del_rule_{r['id']}"):
                delete_rule(r["id"])
                st.rerun()
else:
    st.info("No rules defined yet. Add one below.")

st.divider()

# ------------------------------------------------------------------
# Add new rule
# ------------------------------------------------------------------
st.subheader("Add New Rule")

with st.form("add_rule_form"):
    description = st.text_input(
        "Description", placeholder='e.g. "No A shift the day after a B shift"'
    )
    col1, col2, col3 = st.columns(3)
    preceding = col1.selectbox("Preceding shift", options=shift_code_options)
    following = col2.selectbox("Following shift (must NOT follow)", options=shift_code_options)
    hardness = col3.selectbox(
        "Hardness", options=[3, 2, 1], format_func=lambda x: HARDNESS_LABELS[x]
    )
    add_btn = st.form_submit_button("Add Rule", use_container_width=True)

if add_btn:
    if not description:
        st.warning("Please enter a description for the rule.")
    else:
        create_rule(
            dept_id,
            description,
            hardness,
            None if preceding == "(any)" else preceding,
            None if following == "(any)" else following,
        )
        st.success("Rule added.")
        st.rerun()
