"""
Admin: Edit the draft rota and finalise it.

The draft is shown as a table (dates down the side, shifts across the top).
Clicking a doctor's name opens a dialog to move them to another date and/or
shift. Whoever was on that date and shift is swapped back automatically.
For block shifts the admin can move one day or the whole block.
Clicking an empty shift lets the admin choose a doctor to cover it.
"""
import pandas as pd
import streamlit as st
from datetime import date, timedelta

from components.auth_guard import require_login
from components.sidebar import render_sidebar
from components.rota_grid import build_assignment_map
from services.auth_service import get_department_id
from services.dept_service import staff_label, staff_label_plural
from services.rota_service import (
    get_rota_period,
    get_assignments,
    bulk_upsert_assignments,
    finalise_rota_period,
)
from services.staff_service import list_consultants, list_all_leave_for_period
from services.shift_service import list_shifts
from services.rule_service import list_rules
from services.algorithm_service import validate_assignment
from services.swap_service import (
    occupant,
    plan_assign,
    plan_move,
    plan_remove,
    source_block,
    span_text,
    target_block,
)
from utils.shift_calendar import shift_applies_on

require_login()
render_sidebar()

dept_id = get_department_id()
label = staff_label(dept_id)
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

if not consultants or not shifts:
    st.warning(f"Please configure {label_pl.lower()} and shifts before editing.")
    st.stop()

assignments_raw = get_assignments(active_period_id)
if not assignments_raw:
    st.warning("No rota generated yet. Go to **Generate Rota** first.")
    st.stop()

# ------------------------------------------------------------------
# Lookups
# ------------------------------------------------------------------
amap = build_assignment_map(assignments_raw)
shift_map = {s["code"]: s for s in shifts}
shift_codes = [s["code"] for s in shifts]
names = {c["id"]: c["full_name"] for c in consultants}
colours = {c["id"]: c.get("colour_hex") or "4472C4" for c in consultants}
no_weekends = {c["id"] for c in consultants if c.get("no_weekends")}

leave_lookup: dict[str, set] = {}
for le in list_all_leave_for_period(active_period_id):
    leave_lookup.setdefault(le["consultant_id"], set()).add(le["leave_date"])

start = date.fromisoformat(period["start_date"])
end = date.fromisoformat(period["end_date"])
days = [start + timedelta(days=i) for i in range((end - start).days + 1)]


def _text_colour(hex_bg: str) -> str:
    r, g, b = int(hex_bg[0:2], 16), int(hex_bg[2:4], 16), int(hex_bg[4:6], 16)
    return "#000000" if (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.5 else "#FFFFFF"


# Flash message from the previous change
flash = st.session_state.pop("edit_flash", None)
if flash:
    st.success(flash)

st.info(f"**Period:** {period['label']} ({period['start_date']} → {period['end_date']})")

# ------------------------------------------------------------------
# Rule check summary
# ------------------------------------------------------------------
all_violations = []
for (cid, d), code in amap.items():
    if code:
        for v in validate_assignment(amap, cid, d, code, rules, cid in no_weekends, shifts):
            all_violations.append((cid, d, code, v))

uncovered = [
    (d, code) for d in days for code in shift_codes
    if shift_applies_on(shift_map[code], d) and occupant(amap, d, code) is None
]

if all_violations:
    with st.expander(f"⚠️ {len(all_violations)} rule issue(s) in this draft", expanded=False):
        for cid, d, code, v in all_violations:
            st.write(
                f"- **{names.get(cid, '?')}** on {d.strftime('%a %d %b')} (shift {code}): "
                f"{v['rule']['description']} [hardness {v['rule']['hardness']}]"
            )
if uncovered:
    with st.expander(f"⚠️ {len(uncovered)} shift-day(s) have nobody assigned", expanded=False):
        for d, code in uncovered:
            st.write(f"- {code} on {d.strftime('%a %d %b %Y')}")
if not all_violations and not uncovered:
    st.success("✅ Every shift is covered and no rules are broken.")

st.divider()

# ------------------------------------------------------------------
# Draft rota table (click a cell to edit)
# ------------------------------------------------------------------
st.subheader("Draft Rota")
st.caption(
    f"Click a {label.lower()}'s name to move them to another date or shift. "
    "The person already on that date and shift is swapped back automatically. "
    "Click an empty shift to choose someone to cover it. Grey cells are days the shift does not run."
)

row_labels = [("🗓 " if d.weekday() >= 5 else "") + d.strftime("%a %d %b %Y") for d in days]
cell_text, cell_style = [], []
for d in days:
    texts, styles = [], []
    weekend_bg = "#FFE0B2" if d.weekday() >= 5 else "#FFFFFF"
    for code in shift_codes:
        if not shift_applies_on(shift_map[code], d):
            texts.append("")
            styles.append("background-color: #E0E0E0;")
            continue
        holder = occupant(amap, d, code)
        if holder:
            texts.append(names.get(holder, "(removed)"))
            bg = colours.get(holder, "9E9E9E")
            styles.append(f"background-color: #{bg}; color: {_text_colour(bg)}; font-weight: 600;")
        else:
            texts.append("— empty —")
            styles.append(f"background-color: {weekend_bg}; color: #C62828; font-style: italic;")
    cell_text.append(texts)
    cell_style.append(styles)

df = pd.DataFrame(cell_text, index=row_labels, columns=shift_codes)
styler = df.style.apply(lambda _: pd.DataFrame(cell_style, index=df.index, columns=df.columns), axis=None)

grid_key = f"edit_grid_{st.session_state.get('edit_grid_ver', 0)}"
event = st.dataframe(
    styler,
    key=grid_key,
    on_select="rerun",
    selection_mode="single-cell",
    height=min(38 + 35 * len(days), 720),
    width="stretch",
)

with st.expander("Colour key", expanded=False):
    st.markdown(
        "".join(
            f'<span style="display:inline-block;background:#{colours[c["id"]]};'
            f'color:{_text_colour(colours[c["id"]])};border-radius:4px;padding:2px 8px;'
            f'margin:3px;font-size:12px;">{c["full_name"]}</span>'
            for c in consultants
        ),
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------
# Dialogs
# ------------------------------------------------------------------
def _apply(plan: dict, message: str) -> None:
    bulk_upsert_assignments([
        {
            "rota_period_id": active_period_id,
            "consultant_id": ch["consultant_id"],
            "assignment_date": ch["date"].isoformat(),
            "shift_code": ch["shift_code"],
            "is_manual_edit": True,
        }
        for ch in plan["changes"]
    ])
    st.session_state["edit_flash"] = message
    # A new table key clears the selected cell
    st.session_state["edit_grid_ver"] = st.session_state.get("edit_grid_ver", 0) + 1
    st.session_state.pop("edit_handled_cell", None)
    st.rerun()


def _show_plan(plan: dict) -> bool:
    """Show what will happen. Returns True if the change is allowed."""
    for e in plan["errors"]:
        st.error(e)
    if plan["errors"]:
        return False
    st.markdown("**This will make the following change:**")
    for line in plan["summary"]:
        st.markdown(f"- {line}")
    for w in plan["warnings"]:
        st.warning(w)
    return True


@st.dialog("Move or swap a shift", width="large")
def move_dialog(cid: str, code: str, d: date) -> None:
    shift = shift_map[code]
    st.markdown(f"**{names.get(cid, '?')}** is on **{code}** ({shift['name']}) on **{d.strftime('%A %d %b %Y')}**.")

    block_dates = source_block(amap, cid, code, d, shift, days)
    whole_block = False
    if shift.get("is_block") and len(block_dates) > 1:
        choice = st.radio(
            "What do you want to move?",
            options=["day", "block"],
            format_func=lambda x: "This day only" if x == "day"
            else f"The whole block ({span_text(block_dates)}, {len(block_dates)} days)",
            horizontal=True,
        )
        whole_block = choice == "block"
    src_dates = block_dates if whole_block else [d]

    c1, c2 = st.columns(2)
    tgt_date = c1.date_input(
        "Move to date" + (" (any day in the target block)" if whole_block else ""),
        value=d, min_value=start, max_value=end, format="DD/MM/YYYY",
    )
    if whole_block:
        options = [s["code"] for s in shifts if s.get("is_block") and shift_applies_on(s, tgt_date)]
    else:
        options = [s["code"] for s in shifts if shift_applies_on(s, tgt_date)]
    if not options:
        st.info("No suitable shifts run on that date. Choose another date.")
        return
    tgt_code = c2.selectbox(
        "Move to shift", options=options,
        index=options.index(code) if code in options else 0,
        format_func=lambda x: f"{x} — {shift_map[x]['name']}",
    )

    tgt_dates = target_block(shift_map[tgt_code], tgt_date, days) if whole_block else [tgt_date]
    other = occupant(amap, tgt_dates[0], tgt_code)
    if other and other != cid:
        st.caption(f"Currently on {tgt_code} on {span_text(tgt_dates)}: **{names.get(other, '?')}**")

    plan = plan_move(
        amap, cid, code, src_dates, tgt_code, tgt_dates,
        shifts, names, leave_lookup, no_weekends, rules,
    )
    ok = _show_plan(plan)

    b1, b2 = st.columns(2)
    if b1.button("Confirm", type="primary", disabled=not ok, use_container_width=True):
        _apply(plan, "Change saved. " + " | ".join(plan["summary"]))
    if b2.button("Cancel", use_container_width=True):
        st.session_state["edit_grid_ver"] = st.session_state.get("edit_grid_ver", 0) + 1
        st.rerun()

    # Remove instead of moving. Uses the same "this day / whole block" choice as above.
    st.divider()
    st.markdown("**Or remove them from this shift** (it will be left uncovered)")
    if st.button(
        f"🗑 Remove {names.get(cid, '?')} from {code} on {span_text(src_dates)}",
        use_container_width=True,
    ):
        _apply(
            plan_remove(amap, cid, code, src_dates, names),
            f"Removed {names.get(cid, '?')} from {code} on {span_text(src_dates)}. "
            "Click the empty shift to choose someone to cover it.",
        )


@st.dialog("Cover an empty shift", width="large")
def assign_dialog(code: str, d: date) -> None:
    shift = shift_map[code]
    st.markdown(f"Nobody is on **{code}** ({shift['name']}) on **{d.strftime('%A %d %b %Y')}**.")

    unit = target_block(shift, d, days)
    empty_unit = [x for x in unit if occupant(amap, x, code) is None]
    dates = [d]
    if shift.get("is_block") and len(empty_unit) > 1:
        choice = st.radio(
            "Cover which days?",
            options=["day", "block"],
            format_func=lambda x: "This day only" if x == "day"
            else f"All empty days in this block ({span_text(empty_unit)})",
            horizontal=True,
        )
        if choice == "block":
            dates = empty_unit

    free = [c["id"] for c in consultants if all(amap.get((c["id"], x)) is None for x in dates)]
    if not free:
        st.info(f"Every {label.lower()} is already working on {span_text(dates)}. Move someone first.")
        return
    cid = st.selectbox(f"Choose a {label.lower()}", options=free, format_func=lambda x: names[x])

    plan = plan_assign(amap, cid, code, dates, names, leave_lookup, no_weekends, rules)
    ok = _show_plan(plan)

    b1, b2 = st.columns(2)
    if b1.button("Confirm", type="primary", disabled=not ok, use_container_width=True):
        _apply(plan, "Change saved. " + " | ".join(plan["summary"]))
    if b2.button("Cancel", use_container_width=True):
        st.session_state["edit_grid_ver"] = st.session_state.get("edit_grid_ver", 0) + 1
        st.rerun()


# ------------------------------------------------------------------
# Open the right dialog for the clicked cell
# ------------------------------------------------------------------
cells = event.selection.get("cells", []) if event else []
if cells:
    row_pos, col = cells[0]
    sel_date, sel_code = days[int(row_pos)], str(col)
    cell_id = (grid_key, sel_date.isoformat(), sel_code)

    if not shift_applies_on(shift_map[sel_code], sel_date):
        st.info(f"Shift {sel_code} does not run on {sel_date.strftime('%a %d %b')}.")
    else:
        holder = occupant(amap, sel_date, sel_code)
        open_now = st.session_state.get("edit_handled_cell") != cell_id
        what = (
            f"{names.get(holder, '?')} on {sel_code}, {sel_date.strftime('%a %d %b')}"
            if holder else f"empty {sel_code}, {sel_date.strftime('%a %d %b')}"
        )
        # Lets the admin reopen the dialog after closing it with the X
        reopen = st.button(f"✏️ Edit selected: {what}")
        if open_now or reopen:
            st.session_state["edit_handled_cell"] = cell_id
            if holder:
                move_dialog(holder, sel_code, sel_date)
            else:
                assign_dialog(sel_code, sel_date)

st.divider()

# ------------------------------------------------------------------
# Finalise
# ------------------------------------------------------------------
st.subheader("Finalise Rota")

hard_violations = [v for _, _, _, v in all_violations if v["rule"]["hardness"] == 3]
if hard_violations:
    st.error(
        f"⛔ Cannot finalise: {len(hard_violations)} absolute (hardness-3) rule issue(s) remain. "
        "Resolve them before finalising."
    )
else:
    if uncovered:
        st.warning(f"{len(uncovered)} shift-day(s) are still uncovered. You can still finalise.")
    if st.button("✅ Finalise Rota", type="primary", use_container_width=True):
        finalise_rota_period(active_period_id)
        st.success("Rota finalised. You can now export it from the **Export** page.")
        st.balloons()
        st.rerun()
