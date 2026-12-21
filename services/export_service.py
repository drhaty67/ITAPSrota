"""
Excel export service.

Produces a formatted .xlsx with two tabs:
  Tab 1 — Rota grid: dates as rows, shift columns, consultant cells colour-coded.
  Tab 2 — Dashboard: consultant rows × shift type columns with counts.
"""
from __future__ import annotations

import io
from collections import defaultdict
from datetime import date, timedelta

from openpyxl import Workbook
from openpyxl.styles import (
    PatternFill,
    Font,
    Alignment,
    Border,
    Side,
    numbers,
)
from openpyxl.utils import get_column_letter

WEEKEND_FILL_HEX = "FFD9B3"   # row background for weekend dates
HEADER_FILL_HEX  = "2F5496"   # dark blue header
OFF_TEXT         = ""


def _make_fill(hex_colour: str) -> PatternFill:
    return PatternFill(
        start_color=hex_colour, end_color=hex_colour, fill_type="solid"
    )


def _thin_border() -> Border:
    side = Side(style="thin", color="CCCCCC")
    return Border(left=side, right=side, top=side, bottom=side)


def _text_colour_for_bg(hex_colour: str) -> str:
    """Return black or white font colour depending on background luminance."""
    r = int(hex_colour[0:2], 16)
    g = int(hex_colour[2:4], 16)
    b = int(hex_colour[4:6], 16)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "000000" if luminance > 0.5 else "FFFFFF"


def generate_excel(
    rota_period: dict,
    consultants: list[dict],
    shifts: list[dict],
    assignments: list[dict],
) -> bytes:
    """
    Build and return the Excel workbook as bytes.

    Parameters
    ----------
    rota_period  : rota period dict (must have start_date, end_date, label)
    consultants  : list of consultant dicts (full_name, colour_hex)
    shifts       : list of shift definition dicts (code, name, is_weekend)
    assignments  : list of rota assignment dicts (consultant_id, assignment_date, shift_code)
    """
    wb = Workbook()

    # -----------------------------------------------------------------------
    # Build lookup structures
    # -----------------------------------------------------------------------
    start = date.fromisoformat(rota_period["start_date"])
    end   = date.fromisoformat(rota_period["end_date"])
    days: list[date] = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)

    # {(consultant_id, date_str): shift_code}
    amap: dict[tuple, str | None] = {}
    for a in assignments:
        amap[(a["consultant_id"], a["assignment_date"])] = a.get("shift_code")

    # {consultant_id: colour_hex}
    colour_map = {c["id"]: c.get("colour_hex", "4472C4") for c in consultants}

    # Shift codes list (preserves order)
    shift_codes = [s["code"] for s in shifts]
    shift_name_map = {s["code"]: s["name"] for s in shifts}
    weekend_shift_codes = {s["code"] for s in shifts if s.get("is_weekend")}

    # -----------------------------------------------------------------------
    # TAB 1: Rota Grid
    # -----------------------------------------------------------------------
    ws_rota = wb.active
    ws_rota.title = "Rota"

    header_fill  = _make_fill(HEADER_FILL_HEX)
    header_font  = Font(bold=True, color="FFFFFF", size=11)
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    border       = _thin_border()
    GREY_FILL    = _make_fill("EEEEEE")   # greyed-out cell for incompatible day type

    # Row 1: Period label
    ws_rota.cell(1, 1, rota_period.get("label", "Rota")).font = Font(bold=True, size=13)

    # Row 2: Column headers — Date | shift_code …
    header_row = 2
    ws_rota.cell(header_row, 1, "Date").fill   = header_fill
    ws_rota.cell(header_row, 1).font           = header_font
    ws_rota.cell(header_row, 1).alignment      = header_align
    ws_rota.column_dimensions["A"].width       = 16
    ws_rota.row_dimensions[header_row].height  = 30

    for col_idx, code in enumerate(shift_codes, start=2):
        name = shift_name_map.get(code, "")
        cell = ws_rota.cell(header_row, col_idx, f"{code}\n{name}")
        cell.fill      = header_fill
        cell.font      = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border    = border
        ws_rota.column_dimensions[get_column_letter(col_idx)].width = 22
        ws_rota.row_dimensions[header_row].height = 36

    # Build inverted lookup: {(date_str, shift_code): [consultant, ...]}
    cell_consultants: dict[tuple, list[dict]] = defaultdict(list)
    cons_map = {c["id"]: c for c in consultants}
    for a in assignments:
        code = a.get("shift_code")
        if code:
            c = cons_map.get(a["consultant_id"])
            if c:
                cell_consultants[(a["assignment_date"], code)].append(c)

    # Data rows — one per date
    for row_offset, d in enumerate(days):
        row    = header_row + 1 + row_offset
        is_we  = d.weekday() >= 5
        row_bg = WEEKEND_FILL_HEX if is_we else "FFFFFF"

        # Date cell
        date_cell = ws_rota.cell(row, 1, d.strftime("%a %d %b %Y"))
        date_cell.fill      = _make_fill(row_bg)
        date_cell.font      = Font(bold=is_we, size=10)
        date_cell.alignment = Alignment(horizontal="left", vertical="center")
        date_cell.border    = border

        for col_idx, code in enumerate(shift_codes, start=2):
            shift_is_weekend = code in weekend_shift_codes

            # Grey out cells where the shift type doesn't match the day type
            if shift_is_weekend != is_we:
                cell = ws_rota.cell(row, col_idx, "")
                cell.fill   = GREY_FILL
                cell.border = border
                continue

            names_in_cell = cell_consultants.get((d.isoformat(), code), [])
            if names_in_cell:
                # Join multiple names with line breaks
                display = "\n".join(c["full_name"] for c in names_in_cell)
                # Use the first consultant's colour; multi-person cells get the row bg
                if len(names_in_cell) == 1:
                    bg       = names_in_cell[0].get("colour_hex", "4472C4")
                    text_col = _text_colour_for_bg(bg)
                else:
                    bg       = row_bg
                    text_col = "000000"
            else:
                display  = ""
                bg       = row_bg
                text_col = "AAAAAA"

            cell = ws_rota.cell(row, col_idx, display)
            cell.fill      = _make_fill(bg)
            cell.font      = Font(color=text_col, size=10,
                                  bold=bool(names_in_cell and len(names_in_cell) == 1))
            cell.alignment = Alignment(horizontal="center", vertical="center",
                                       wrap_text=True)
            cell.border    = border

        ws_rota.row_dimensions[row].height = 18

    # Freeze header rows
    ws_rota.freeze_panes = ws_rota.cell(header_row + 1, 2)

    # -----------------------------------------------------------------------
    # TAB 2: Dashboard / Summary
    # -----------------------------------------------------------------------
    ws_dash = wb.create_sheet(title="Dashboard")

    # Count shifts per consultant per code
    counts: dict[tuple, int] = defaultdict(int)
    for a in assignments:
        code = a.get("shift_code")
        if code:
            counts[(a["consultant_id"], code)] += 1

    # Header row
    ws_dash.cell(1, 1, "Consultant").fill = header_fill
    ws_dash.cell(1, 1).font = header_font
    ws_dash.cell(1, 1).alignment = header_align
    ws_dash.column_dimensions["A"].width = 22

    for col_idx, code in enumerate(shift_codes, start=2):
        cell = ws_dash.cell(1, col_idx, f"{code}\n{shift_name_map.get(code,'')}")
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        ws_dash.column_dimensions[get_column_letter(col_idx)].width = 12

    # Total column
    total_col = len(shift_codes) + 2
    ws_dash.cell(1, total_col, "Total").fill = header_fill
    ws_dash.cell(1, total_col).font = header_font
    ws_dash.cell(1, total_col).alignment = header_align
    ws_dash.column_dimensions[get_column_letter(total_col)].width = 10

    ws_dash.row_dimensions[1].height = 36

    # Data rows
    for row_idx, c in enumerate(consultants, start=2):
        name_cell = ws_dash.cell(row_idx, 1, c["full_name"])
        name_cell.fill = _make_fill(c.get("colour_hex", "4472C4"))
        name_cell.font = Font(
            bold=True,
            color=_text_colour_for_bg(c.get("colour_hex", "4472C4")),
            size=10,
        )
        name_cell.alignment = Alignment(horizontal="left", vertical="center")
        name_cell.border = border

        total = 0
        for col_idx, code in enumerate(shift_codes, start=2):
            count = counts.get((c["id"], code), 0)
            total += count
            cell = ws_dash.cell(row_idx, col_idx, count if count else "")
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border
            if count:
                cell.fill = _make_fill("EBF3FB")

        total_cell = ws_dash.cell(row_idx, total_col, total)
        total_cell.font = Font(bold=True, size=10)
        total_cell.alignment = Alignment(horizontal="center", vertical="center")
        total_cell.border = border

    ws_dash.freeze_panes = ws_dash.cell(2, 2)

    # -----------------------------------------------------------------------
    # Serialise to bytes
    # -----------------------------------------------------------------------
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()
