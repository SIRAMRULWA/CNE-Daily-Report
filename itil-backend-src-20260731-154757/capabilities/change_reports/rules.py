# Author: Sihle Mrulwa
"""Business rules for the CNE Changes report."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, time

# Confirmed rule: the AM/PM of the scheduled start decides the Time column.
# AM (00:00-11:59) = Day, PM (12:00-23:59) = Night.
NOON = time(12, 0)
SYSTEM_CI = "Change"          # System(CI's) is fixed for now.

# Display order for Helix task statuses. Statuses are shown exactly as Helix
# records them; any status not listed here is appended alphabetically.
STATUS_ORDER = ["Staged", "Assigned", "Pending", "Work In Progress", "Work in Progress",
                "Waiting", "Closed", "Cancelled", "Bypassed", "Success"]


def time_window(scheduled_start: datetime | None) -> str:
    """Day = scheduled start in the AM (00:00-11:59); Night = PM (12:00-23:59).

    Times are workspace-local (Africa/Johannesburg). A change with no
    scheduled start is shown as Day.
    """
    if scheduled_start is None:
        return "Day"
    return "Day" if scheduled_start.time() < NOON else "Night"


def product_category(*tiers: str | None) -> str | None:
    """Category 1: the change's Product category tiers joined with ':'."""
    parts = [str(tier).strip() for tier in tiers if tier and str(tier).strip()]
    return ":".join(parts) or None


def ordered_statuses(statuses) -> list[str]:
    present = {status for status in statuses if status}
    known = [status for status in STATUS_ORDER if status in present]
    return known + sorted(present - set(known), key=str.casefold)


def window_days() -> tuple[int, int]:
    """Refresh window: days back and days ahead of today (scheduled start)."""
    back = max(int(os.getenv("CHANGE_REPORT_LOOKBACK_DAYS", "7")), 0)
    ahead = max(int(os.getenv("CHANGE_REPORT_LOOKAHEAD_DAYS", "7")), 0)
    return back, ahead


@dataclass
class ChangeRow:
    request_id: str
    task_id: str
    division: str
    assignee_group: str
    assignee: str | None
    scheduled_start: datetime | None
    scheduled_end: datetime | None
    product_category: str | None
    summary: str | None
    status: str | None
    status_reason: str | None
    change_status: str | None
    source: str

    @property
    def time_window(self) -> str:
        return time_window(self.scheduled_start)
