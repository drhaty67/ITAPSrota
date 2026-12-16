"""
Rota grid component.

Renders a read-only HTML table of the rota: dates as rows, consultants as columns.
Each cell shows the shift code, coloured with the consultant's unique colour.
Weekend rows have a distinct background.
"""
import streamlit as st
from datetime import date


WEEKEND_BG = "FFD9B3"   # light orange for weekend rows
OFF_TEXT   = "—"


def render_rota_grid(
    days: list[date],
    consultants: list[dict],
    assignment_map: dict,          # {(consultant_id, date): shift_code | None}
    title: str = "Rota",
) -> None:
    """
    Render a read-only HTML rota grid.

    Parameters
    ----------
    days           : ordered list of date objects
    consultants    : list of consultant dicts (must have 'full_name', 'colour_hex')
    assignment_map : {(consultant_id, date_obj): shift_code_or_None}
    title          : section heading
    """
    st.subheader(title)

    # Build HTML table
    header_cells = "".join(
        f'<th style="background:#{c["colour_hex"]};color:#fff;padding:4px 8px;">'
        f'{c["full_name"]}</th>'
        for c in consultants
    )
    rows_html = ""
    for d in days:
        is_we = d.weekday() >= 5
        row_bg = f"#{WEEKEND_BG}" if is_we else "#ffffff"
        date_label = d.strftime("%a %d %b")
        cells = ""
        for c in consultants:
            code = assignment_map.get((c["id"], d))
            if code:
                cell_bg = f"#{c['colour_hex']}"
                text_colour = "#ffffff"
                display = code
            else:
                cell_bg = row_bg
                text_colour = "#888888"
                display = OFF_TEXT
            cells += (
                f'<td style="background:{cell_bg};color:{text_colour};'
                f'text-align:center;padding:3px 6px;border:1px solid #ddd;">'
                f'{display}</td>'
            )
        rows_html += (
            f'<tr style="background:{row_bg};">'
            f'<td style="padding:3px 8px;font-weight:{"bold" if is_we else "normal"};'
            f'background:{row_bg};border:1px solid #ddd;">{date_label}</td>'
            f'{cells}</tr>'
        )

    table_html = f"""
    <div style="overflow-x:auto;">
      <table style="border-collapse:collapse;font-size:13px;width:100%;">
        <thead>
          <tr>
            <th style="padding:4px 8px;text-align:left;">Date</th>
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


def build_assignment_map(assignments: list[dict]) -> dict:
    """
    Convert a list of assignment dicts from Supabase into the
    {(consultant_id, date): shift_code} lookup used by the grid.
    """
    result = {}
    for a in assignments:
        d = date.fromisoformat(a["assignment_date"])
        result[(a["consultant_id"], d)] = a.get("shift_code")
    return result
