"""
Admin: Configure rota rules.

This page has four sections:
  1. Shift targets — how many of each shift type each person should work
  2. Sequence rules — constraints on shift ordering (e.g. no A after B)
  3. Shift modifications — per-person modifications (e.g. Dr Smith does ½ B)
  4. Free-text notes — any other instructions for the rota drafter / algorithm
"""
import streamlit as st
from components.auth_guard import require_login
from components.sidebar import render_sidebar
from services.auth_service import get_current_user, get_department_id
from services.dept_service import staff_label, staff_label_plural
from services.rule_service import list_rules, create_rule, update_rule, delete_rule
from services.shift_service import (
    list_shifts,
    list_shift_targets,
    upsert_shift_target,
    list_shift_modifications,
    upsert_shift_modification,
    delete_shift_modification,
    get_rota_notes,
    save_rota_notes,
)
from services.staff_service import list_consultants

require_login()
render_sidebar()

user = get_current_user()
dept_id    = get_department_id()
label      = staff_label(dept_id)
label_pl   = staff_label_plural(dept_id)

shifts     = list_shifts(dept_id)
shift_codes = [s["code"] for s in shifts]
shift_code_options = ["(any)"] + shift_codes
consultants = list_consultants(dept_id)

HARDNESS_LABELS = {
    3: "3 — Absolute (never violated)",
    2: "2 — Mildly hard (avoided if possible)",
    1: "1 — Soft (best effort)",
}

st.title("📏 Configure Rota Rules")
st.divider()

# ==================================================================
# SECTION 1 — Shift targets per person
# ==================================================================
st.subheader(f"1. Shift Targets per {label}")
st.caption(
    f"Set how many of each shift type each {label.lower()} should work over the rota period. "
    "For block shifts, count blocks (a 7-day block counts as 1). "
    "Leave a shift at 0 for everyone to share it out evenly."
)

if not consultants:
    st.info(f"No {label_pl.lower()} configured yet. Add them in **Configure Staff** first.")
elif not shifts:
    st.info("No shifts configured yet. Add them in **Configure Shifts** first.")
else:
    # Load existing targets into a lookup {(consultant_id, shift_code): target_count}
    existing_targets = {
        (t["consultant_id"], t["shift_code"]): t["target_count"]
        for t in list_shift_targets(dept_id)
    }

    with st.form("shift_targets_form"):
        # Build a grid: rows = consultants, cols = shift codes
        header_cols = st.columns([3] + [1] * len(shift_codes))
        header_cols[0].markdown(f"**{label}**")
        for i, code in enumerate(shift_codes):
            header_cols[i + 1].markdown(f"**{code}**")

        new_targets = {}
        for c in consultants:
            row_cols = st.columns([3] + [1] * len(shift_codes))
            row_cols[0].write(c["full_name"])
            for i, code in enumerate(shift_codes):
                current = existing_targets.get((c["id"], code), 0)
                val = row_cols[i + 1].number_input(
                    label="",
                    min_value=0,
                    step=1,
                    value=int(current),
                    key=f"tgt_{c['id']}_{code}",
                    label_visibility="collapsed",
                )
                new_targets[(c["id"], code)] = val

        save_targets = st.form_submit_button("💾 Save all targets", use_container_width=True)

    if save_targets:
        for (cid, code), count in new_targets.items():
            upsert_shift_target(dept_id, cid, code, count)
        st.success("Shift targets saved.")
        st.rerun()

st.divider()

# ==================================================================
# SECTION 2 — Sequence rules
# ==================================================================
st.subheader("2. Sequence Rules")
st.caption(
    "Rules that constrain the order of shifts. "
    "**Hardness 3 = absolute** (never violated), "
    "**2 = mildly hard**, **1 = soft** (best effort)."
)

rules = list_rules(dept_id)

if rules:
    for r in rules:
        badge = {3: "🔴", 2: "🟡", 1: "🟢"}[r["hardness"]]
        with st.expander(f"{badge} [{r['hardness']}] {r['description']}"):
            with st.form(f"edit_rule_{r['id']}"):
                new_desc = st.text_input("Description", value=r["description"])
                col1, col2, col3 = st.columns(3)
                pre_idx = shift_code_options.index(r["preceding_shift_code"] or "(any)")
                fol_idx = shift_code_options.index(r["following_shift_code"] or "(any)")
                new_pre = col1.selectbox(
                    "Preceding shift", options=shift_code_options,
                    index=pre_idx, key=f"pre_{r['id']}",
                )
                new_fol = col2.selectbox(
                    "Must NOT follow with", options=shift_code_options,
                    index=fol_idx, key=f"fol_{r['id']}",
                )
                new_hard = col3.selectbox(
                    "Hardness", options=[3, 2, 1],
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

            if st.button("🗑 Delete", key=f"del_rule_{r['id']}"):
                delete_rule(r["id"])
                st.rerun()
else:
    st.info("No sequence rules yet. Add one below.")

st.markdown("**Add sequence rule**")
with st.form("add_rule_form"):
    description = st.text_input(
        "Description", placeholder='e.g. "No A shift the day after a B shift"'
    )
    col1, col2, col3 = st.columns(3)
    preceding = col1.selectbox("Preceding shift", options=shift_code_options)
    following = col2.selectbox("Must NOT follow with", options=shift_code_options)
    hardness  = col3.selectbox("Hardness", options=[3, 2, 1],
                               format_func=lambda x: HARDNESS_LABELS[x])
    add_rule_btn = st.form_submit_button("Add Rule", use_container_width=True)

if add_rule_btn:
    if not description:
        st.warning("Please enter a description.")
    else:
        create_rule(
            dept_id, description, hardness,
            None if preceding == "(any)" else preceding,
            None if following == "(any)" else following,
        )
        st.success("Rule added.")
        st.rerun()

st.divider()

# ==================================================================
# SECTION 3 — Per-person shift modifications
# ==================================================================
st.subheader(f"3. {label} Shift Modifications")
st.caption(
    f"Record any modifications to shift types for specific {label_pl.lower()}, "
    'e.g. "Dr Smith does ½ B shifts" or "Dr Jones — long day variant only". '
    "These are stored as notes and factored in during rota generation."
)

if not consultants or not shifts:
    st.info(f"Configure {label_pl.lower()} and shifts first.")
else:
    existing_mods = {
        (m["consultant_id"], m["shift_code"]): m
        for m in list_shift_modifications(dept_id)
    }

    for c in consultants:
        c_mods = {code: existing_mods[(c["id"], code)]
                  for code in shift_codes
                  if (c["id"], code) in existing_mods}
        label_str = f"🩺 {c['full_name']}"
        if c_mods:
            label_str += f"  •  {len(c_mods)} modification(s)"

        with st.expander(label_str):
            # Show and delete existing mods
            for code, mod in c_mods.items():
                col_a, col_b, col_c = st.columns([1, 3, 1])
                col_a.write(f"**{code}**")
                col_b.write(mod["modification_label"])
                if col_c.button("Remove", key=f"rm_mod_{mod['id']}"):
                    delete_shift_modification(mod["id"])
                    st.rerun()

            # Add / update modification
            with st.form(f"mod_form_{c['id']}"):
                mc1, mc2 = st.columns(2)
                mod_code = mc1.selectbox(
                    "Shift type", options=shift_codes, key=f"mcode_{c['id']}"
                )
                mod_label = mc2.text_input(
                    "Modification", placeholder='e.g. "1/2 B" or "Morning only"',
                    key=f"mlabel_{c['id']}",
                )
                mod_notes = st.text_input(
                    "Additional notes (optional)", key=f"mnotes_{c['id']}"
                )
                add_mod_btn = st.form_submit_button("Save modification")
            if add_mod_btn:
                if not mod_label:
                    st.warning("Please enter the modification description.")
                else:
                    upsert_shift_modification(
                        dept_id, c["id"], mod_code, mod_label,
                        mod_notes or None,
                    )
                    st.success("Saved.")
                    st.rerun()

st.divider()

# ==================================================================
# SECTION 4 — Free-text rota notes
# ==================================================================
st.subheader("4. Additional Rota Instructions")
st.caption(
    "Use this space to describe any other specific requirements, constraints, or preferences "
    "for this rota that are not captured by the structured rules above. "
    "These notes will be displayed to anyone drafting or reviewing the rota."
)

current_notes = get_rota_notes(dept_id)

with st.form("rota_notes_form"):
    notes_text = st.text_area(
        "Free-text instructions",
        value=current_notes,
        height=200,
        placeholder=(
            "e.g. Dr Ahmed should not be scheduled on consecutive weekends where possible.\n"
            "Night shifts before bank holidays should be distributed evenly.\n"
            "Cover for the on-call consultant must always include at least one ST4+."
        ),
    )
    save_notes = st.form_submit_button("💾 Save notes", use_container_width=True)

if save_notes:
    save_rota_notes(dept_id, notes_text)
    st.success("Notes saved.")
