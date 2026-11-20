# Author: Sihle Mrulwa
"""CNE Changes report use cases: the screen payload, records and the Excel file."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from capabilities.change_reports import repository, workbook
from capabilities.change_reports.rules import ordered_statuses

REPORT_TIMEZONE = os.getenv("WORKSPACE_TIMEZONE", "Africa/Johannesburg")
DIVISION_ORDER = ["INTSS", "NSD", "CDN", "CVDI"]


def date_window(report_date: date | None, period: Literal["day", "week"]) -> tuple[date, date, date]:
    selected = report_date or datetime.now(ZoneInfo(REPORT_TIMEZONE)).date()
    if period == "week":
        start = selected - timedelta(days=selected.weekday())
        return selected, start, start + timedelta(days=6)
    return selected, selected, selected


def _date_response(selected: date, start: date, end: date, period: str) -> dict:
    today = datetime.now(ZoneInfo(REPORT_TIMEZONE)).date()
    return {
        "report_date": str(selected),
        "period": period,
        "date_from": str(start),
        "date_to": str(end),
        "current_date": str(today),
        "is_historical": end < today,
        "timezone": REPORT_TIMEZONE,
    }


def _count(rows: list[dict], statuses: list[str]) -> dict:
    counts = {status: 0 for status in statuses}
    for row in rows:
        counts[row.get("status") or ""] = counts.get(row.get("status") or "", 0) + 1
    counts["total"] = len(rows)
    return counts


def _configured_divisions() -> list[str]:
    from pipeline.division_groups import list_divisions

    names = [row["division"] for row in list_divisions()]
    return sorted(names, key=lambda d: (DIVISION_ORDER.index(d) if d in DIVISION_ORDER else 99, d))


def summarise(records: list[dict], divisions: list[str]) -> dict:
    statuses = ordered_statuses(record.get("status") for record in records)
    breakdown = []
    for division in divisions:
        in_division = [r for r in records if r["division"] == division]
        groups = []
        for group in sorted({r["assignee_group"] for r in in_division}, key=str.casefold):
            rows = [r for r in in_division if r["assignee_group"] == group]
            groups.append({
                "assignee_group": group,
                "rows": {
                    "Total": _count(rows, statuses),
                    "Day": _count([r for r in rows if r["time_window"] == "Day"], statuses),
                    "Night": _count([r for r in rows if r["time_window"] == "Night"], statuses),
                },
            })
        breakdown.append({
            "division": division,
            "total": len(in_division),
            "day": sum(1 for r in in_division if r["time_window"] == "Day"),
            "night": sum(1 for r in in_division if r["time_window"] == "Night"),
            "groups": groups,
        })
    by_status = _count(records, statuses)
    by_status.pop("total")
    return {
        "statuses": statuses,
        "kpis": {
            "total_changes": len(records),
            "day_changes": sum(1 for r in records if r["time_window"] == "Day"),
            "night_changes": sum(1 for r in records if r["time_window"] == "Night"),
            "by_status": by_status,
            "division_count": len({r["division"] for r in records}),
            "assignee_group_count": len({r["assignee_group"] for r in records}),
        },
        "breakdown": breakdown,
    }


def change_report_view(report_date: date | None = None, period: Literal["day", "week"] = "day",
                       division: str | None = None, assignee_group: str | None = None,
                       status: str | None = None, time_window: str | None = None) -> dict:
    selected, start, end = date_window(report_date, period)
    division = (division or "").strip() or None
    rows = repository.records(start, end, division, assignee_group, status, time_window)
    divisions = [division] if division else _configured_divisions()
    payload = {
        **_date_response(selected, start, end, period),
        "filters": {"division": division, "assignee_group": assignee_group,
                    "status": status, "time_window": time_window},
        **summarise(rows, divisions),
        "records": rows,
        "count": len(rows),
        "data_available": bool(rows),
        "last_refreshed_at": repository.last_successful_refresh(),
    }
    return payload


def change_report_records(**kwargs) -> dict:
    view = change_report_view(**kwargs)
    return {key: view[key] for key in ("report_date", "period", "date_from", "date_to",
                                       "timezone", "filters", "records", "count")}


def change_report_workbook(report_date: date | None = None, period: Literal["day", "week"] = "day",
                           division: str | None = None, assignee_group: str | None = None,
                           status: str | None = None, time_window: str | None = None) -> tuple[str, bytes, int]:
    selected, start, end = date_window(report_date, period)
    rows = repository.records(start, end, (division or "").strip() or None, assignee_group, status, time_window)
    return workbook.filename(start if period == "week" else selected, period, division), workbook.build(rows), len(rows)
