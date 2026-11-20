# Author: Sihle Mrulwa
"""Excel workbook for the CNE Changes report, in the existing attachment style.

Same styling as notifications/reports.py: red header row with white bold text,
rows tinted by status, frozen header and filters. Sheets: All Changes, then one
sheet per department (assignee group), like the Daily Report attachment.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

COLUMNS = [
    ("division", "Division", 10),
    ("date", "Date", 26),
    ("time_window", "Time", 8),
    ("request_id", "# Change Number", 18),
    ("system_ci", "System(CI's)", 12),
    ("product_category", "Category 1", 26),
    ("assignee_group", "Department", 36),
    ("summary", "Change Description", 60),
    ("assignee", "Implementer", 24),
    ("status", "Status", 18),
]

# Existing palette (SLA_ROW_COLOURS / email tiles), one colour per Helix status.
STATUS_COLOURS = {
    "staged": ("F0F0F0", "5C5C5C"),
    "assigned": ("EDF7ED", "0A7A0A"),
    "pending": ("F4EAF7", "6A1B75"),
    "work in progress": ("FFF8E6", "C47000"),
    "closed": ("EAF7F4", "007C6C"),
    "cancelled": ("FFF0F0", "CC0000"),
}
DEFAULT_COLOURS = ("F0F0F0", "5C5C5C")
TIME_COLOURS = {"Day": "0057A8", "Night": "6A1B75"}
INVALID_SHEET_TITLE = re.compile(r"[\\/*?:\[\]]")


def status_colours(status: str | None) -> tuple[str, str]:
    return STATUS_COLOURS.get(str(status or "").strip().lower(), DEFAULT_COLOURS)


def _value(key: str, record: dict):
    if key == "date":
        start = record.get("scheduled_start")
        return start.strftime("%A %d %B %Y") if isinstance(start, (date, datetime)) else ""
    value = record.get(key)
    return "" if value is None else value


def _sheet_title(name: str, used: set[str]) -> str:
    base = (INVALID_SHEET_TITLE.sub("-", name).strip().strip("'") or "Unassigned")[:31]
    title, n = base, 2
    while title.casefold() in used:
        suffix = f" ({n})"
        title, n = f"{base[:31 - len(suffix)]}{suffix}", n + 1
    used.add(title.casefold())
    return title


def _populate(sheet, records: list[dict]) -> None:
    sheet.append([label for _key, label, _width in COLUMNS])
    for record in records:
        sheet.append([_value(key, record) for key, _label, _width in COLUMNS])
        row = sheet[sheet.max_row]
        background, text = status_colours(record.get("status"))
        for cell in row:
            cell.fill = PatternFill("solid", fgColor=background)
        row[9].font = Font(color=text, bold=True)
        row[2].font = Font(color=TIME_COLOURS.get(record.get("time_window"), "1A1A1A"), bold=True)
    for cell in sheet[1]:
        cell.fill = PatternFill("solid", fgColor="E60000")
        cell.font = Font(color="FFFFFF", bold=True)
    for index, (_key, _label, width) in enumerate(COLUMNS, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{max(sheet.max_row, 1)}"


def build(records: list[dict]) -> bytes:
    workbook = Workbook()
    workbook.properties.creator = "CNE Changes Report"
    first = workbook.active
    first.title = "All Changes"
    _populate(first, records)
    groups: dict[str, list[dict]] = {}
    for record in records:
        groups.setdefault(str(record.get("assignee_group") or "Unassigned"), []).append(record)
    used = {"all changes"}
    for group in sorted(groups, key=str.casefold):
        _populate(workbook.create_sheet(_sheet_title(group, used)), groups[group])
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def filename(report_date: date, period: str, division: str | None = None) -> str:
    scope = (division or "cne").lower()
    suffix = "week-" if period == "week" else ""
    return f"cne-changes-{scope}-{suffix}{report_date.isoformat()}.xlsx"
