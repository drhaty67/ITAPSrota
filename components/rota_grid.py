"""
Rota grid component.

Layout: dates as rows, shift codes as columns, consultant names in cells.
Each consultant has a unique colour — their name is shown in that colour.
Weekend rows have a distinct background colour.
A shift code column only appears on days appropriate to it:
  - weekend shifts  → only shown on Saturday / Sunday rows
  - weekday shifts  → only shown on Monday – Friday rows
"""
import streamlit as st
from datetime import date

WEEKEND_BG  = "FFF3E0"   # warm light orange for weekend rows
WEEKDAY_BG  = "FFFFFF"
HEADER_BG   = "2F5496"
EMPTY_TEXT  = ""


def _text_colour(hex_bg: str) -> str:
    """Return black or white depending on background luminance."""
    r, g, b = int(hex_bg[0:2], 16), int(hex_bg[2:4], 16), int(hex_bg[4:6], 16)
    return "000000" if (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.5 else "ffffff"


def render_rota_grid(
    days: list[date],
    consultants: list[dict],
    shifts: list[dict],
    assignment_map: dict,
    title: str = "Rota",
) -> None:
    """
    Render a read-only HTML rota grid.

    Layout
    ------
    - Column 0  : Date
    - Columns 1+ : one column per shift code (weekday shifts only shown on
                   weekdays; weekend shifts only shown on weekends)
    - Cells      : consultant name(s) assigned to that shift on that date,
                   rendered in the consultant's unique colour

    Parameters
    ----------
    days           : ordered list of date objects
    consultants    : list of dicts — must have 'id', 'full_name', 'colour_hex'
    shifts         : list of shift definition dicts — must have 'code', 'is_weekend'
    assignment_map : {(consultant_id, date_obj): shift_code | None}
    title          : section heading
    """
    st.subheader(title)

    if not shifts:
        st.info("No shifts configured.")
        return

    # Separate shifts by type
    weekday_shift_codes  = [s["code"] for s in shifts if not s.get("is_weekend")]
    weekend_shift_codes  = [s["code"] for s in shifts if s.get("is_weekend")]
    all_shift_codes      = [s["code"] for s in shifts]  # preserves definition order

    # Reverse lookup: consultant_id → dict
    consultant_map = {c["id"]: c for c in consultants}

    # Build inverted lookup: {(date, shift_code): [consultant_name, ...]}
    # so we know which names to display in each cell
    cell_map: dict[tuple, list[dict]] = {}
    for (cid, d), code in assignment_map.items():
        if code is None:
            continue
        key = (d, code)
        if key not in cell_map:
            cell_map[key] = []
        c = consultant_map.get(cid)
        if c:
            cell_map[key].append(c)

    # ------------------------------------------------------------------
    # Build HTML
    # ------------------------------------------------------------------
    # Header row — shift code columns
    header_cells = "".join(
        f'<th style="background:#{HEADER_BG};color:#fff;padding:5px 10px;'
        f'text-align:center;white-space:nowrap;">{code}</th>'
        for code in all_shift_codes
    )

    rows_html = ""
    for d in days:
        is_we   = d.weekday() >= 5
        row_bg  = WEEKEND_BG if is_we else WEEKDAY_BG
        we_bold = "bold" if is_we else "normal"
        date_label = d.strftime("%a %d %b %Y")

        cells_html = ""
        for code in all_shift_codes:
            shift_is_weekend = code in weekend_shift_codes

            # A weekend shift column on a weekday row (or vice versa) → grey out
            if shift_is_weekend != is_we:
                cells_html += (
                    f'<td style="background:#f0f0f0;border:1px solid #ddd;'
                    f'text-align:center;padding:3px 6px;">'
                    f'<span style="color:#cccccc;font-size:11px;">—</span></td>'
                )
                continue

            names = cell_map.get((d, code), [])
            if names:
                # Multiple consultants can share a shift on the same day
                name_spans = " ".join(
                    f'<span style="display:inline-block;'
                    f'background:#{c["colour_hex"]};'
                    f'color:#{_text_colour(c["colour_hex"])};'
                    f'border-radius:3px;padding:1px 5px;margin:1px;'
                    f'font-size:11px;white-space:nowrap;">'
                    f'{c["full_name"]}</span>'
                    for c in names
                )
                cells_html += (
                    f'<td style="background:{row_bg};border:1px solid #ddd;'
                    f'padding:3px 6px;vertical-align:middle;">'
                    f'{name_spans}</td>'
                )
            else:
                cells_html += (
                    f'<td style="background:{row_bg};border:1px solid #ddd;'
                    f'text-align:center;padding:3px 6px;">'
                    f'<span style="color:#cccccc;">—</span></td>'
                )

        rows_html += (
            f'<tr>'
            f'<td style="padding:4px 10px;font-weight:{we_bold};'
            f'background:{row_bg};border:1px solid #ddd;white-space:nowrap;">'
            f'{"🗓 " if is_we else ""}{date_label}</td>'
            f'{cells_html}'
            f'</tr>'
        )

    table_html = f"""
    <div style="overflow-x:auto;margin-bottom:16px;">
      <table style="border-collapse:collapse;font-size:13px;min-width:100%;">
        <thead>
          <tr>
            <th style="background:#{HEADER_BG};color:#fff;padding:5px 10px;
                text-align:left;white-space:nowrap;">Date</th>
            {header_cells}
          </tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>
    </div>
    """
    st.markdown(table_html, unsafe_allow_html=True)

    # Colour key
    with st.expander("Colour key", expanded=False):
        key_html = "".join(
            f'<span style="display:inline-block;background:#{c["colour_hex"]};'
            f'color:#{_text_colour(c["colour_hex"])};border-radius:4px;'
            f'padding:2px 8px;margin:3px;font-size:12px;">'
            f'{c["full_name"]}</span>'
            for c in consultants
        )
        st.markdown(key_html, unsafe_allow_html=True)


def build_assignment_map(assignments: list[dict]) -> dict:
    """
    Convert a list of assignment dicts from Supabase into the
    {(consultant_id, date_obj): shift_code} lookup used by the grid.
    """
    result = {}
    for a in assignments:
        d = date.fromisoformat(a["assignment_date"])
        result[(a["consultant_id"], d)] = a.get("shift_code")
    return result
