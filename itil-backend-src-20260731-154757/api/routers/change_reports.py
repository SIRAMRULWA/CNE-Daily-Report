# Author: Sihle Mrulwa
"""HTTP adapter for the CNE Changes report (screen payload and Excel export)."""

from datetime import date
from typing import Literal

from fastapi import Query
from fastapi.responses import Response

from capabilities.change_reports import change_report_view, change_report_workbook

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def get_change_report(
    report_date: date | None = Query(default=None, description="Selected date (defaults to today)"),
    period: Literal["day", "week"] = Query(default="day", description="day, or the Monday-Sunday week"),
    division: str | None = Query(default=None),
    assignee_group: str | None = Query(default=None, description="Department (task assignee group)"),
    status: str | None = Query(default=None, description="Helix task status, exactly as recorded"),
    time_window: Literal["Day", "Night"] | None = Query(default=None),
):
    """Changes scheduled on the selected day or week, by division, department and Helix status."""
    return change_report_view(
        report_date=report_date, period=period, division=division,
        assignee_group=assignee_group, status=status, time_window=time_window,
    )


def export_change_report(
    report_date: date | None = Query(default=None),
    period: Literal["day", "week"] = Query(default="day"),
    division: str | None = Query(default=None),
    assignee_group: str | None = Query(default=None),
    status: str | None = Query(default=None),
    time_window: Literal["Day", "Night"] | None = Query(default=None),
):
    """Download the CNE Changes Excel workbook for the same filters."""
    filename, content, _count = change_report_workbook(
        report_date=report_date, period=period, division=division,
        assignee_group=assignee_group, status=status, time_window=time_window,
    )
    return Response(
        content=content,
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
