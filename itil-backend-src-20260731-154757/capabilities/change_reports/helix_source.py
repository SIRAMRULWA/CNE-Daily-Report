# Author: Sihle Mrulwa
"""Read scheduled changes and their tasks directly from BMC Helix.

1. CHG:Infrastructure Change, by Scheduled Start Date inside the window:
   change number, schedule, summary, status and Product category tiers.
2. TMS:Task for those changes: task assignee group (Department),
   assignee (Implementer) and task status.

Field names are configurable because Helix forms can be customised.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime

import requests

from capabilities.change_reports.rules import ChangeRow, product_category
from helix.client import HelixClient
from helix.config import CHANGE_FORM, HELIX_BASE_URL, PAGE_SIZE, REQUEST_SLEEP_SECONDS, VERIFY_SSL
from helix.datetime_utils import format_helix_timestamp, parse_helix_datetime
from helix.query import HelixQueryBuilder

logger = logging.getLogger(__name__)


def _field(name: str, default: str) -> str:
    return os.getenv(name, default).strip() or default


CHG_ID = _field("CHANGE_REPORT_CHG_ID_FIELD", "Infrastructure Change ID")
CHG_START = _field("CHANGE_REPORT_CHG_START_FIELD", "Scheduled Start Date")
CHG_END = _field("CHANGE_REPORT_CHG_END_FIELD", "Scheduled End Date")
CHG_SUMMARY = _field("CHANGE_REPORT_CHG_SUMMARY_FIELD", "Description")
CHG_STATUS = _field("CHANGE_REPORT_CHG_STATUS_FIELD", "Change Request Status")
CHG_PRODUCT_TIERS = [
    _field("CHANGE_REPORT_PRODUCT_TIER1_FIELD", "Product Cat Tier 1(2)"),
    _field("CHANGE_REPORT_PRODUCT_TIER2_FIELD", "Product Cat Tier 2 (2)"),
    _field("CHANGE_REPORT_PRODUCT_TIER3_FIELD", "Product Cat Tier 3 (2)"),
]
TASK_FORM = _field("CHANGE_REPORT_TASK_FORM", "TMS:Task")
TASK_PARENT = _field("CHANGE_REPORT_TASK_PARENT_FIELD", "RootRequestID")
TASK_ID = _field("CHANGE_REPORT_TASK_ID_FIELD", "Task ID")
TASK_GROUP = _field("CHANGE_REPORT_TASK_GROUP_FIELD", "Assignee Group")
TASK_ASSIGNEE = _field("CHANGE_REPORT_TASK_ASSIGNEE_FIELD", "Assignee")
TASK_STATUS = _field("CHANGE_REPORT_TASK_STATUS_FIELD", "Status")
TASK_REASON = _field("CHANGE_REPORT_TASK_REASON_FIELD", "StatusReasonSelection")
TASK_SUMMARY = _field("CHANGE_REPORT_TASK_SUMMARY_FIELD", "Summary")
LOOKUP_BATCH = max(int(os.getenv("HELIX_CHANGE_LOOKUP_BATCH_SIZE", "50")), 1)


def _text(value) -> str | None:
    text = str(value or "").strip()
    return text or None


class HelixChangeSource:
    name = "helix_api"

    def __init__(self, client: HelixClient | None = None):
        self.client = client or HelixClient()
        self.query = HelixQueryBuilder()

    def is_configured(self) -> bool:
        return self.client.is_configured()

    def _get(self, form: str, qualification: str, offset: int = 0, limit: int = PAGE_SIZE) -> list[dict]:
        response = requests.get(
            f"{HELIX_BASE_URL.rstrip('/')}/api/arsys/v1/entry/{form}",
            params={"q": qualification, "limit": limit, "offset": offset},
            headers={"Authorization": f"AR-JWT {self.client.authenticate()}", "Accept": "application/json"},
            timeout=180,
            verify=VERIFY_SSL,
            proxies=self.client.proxies(),
        )
        if not response.ok:
            logger.error("Helix %s query failed: %s", form, response.text[:2000])
        response.raise_for_status()
        return response.json().get("entries", [])

    def _all(self, form: str, qualification: str) -> list[dict]:
        entries, offset = [], 0
        while True:
            page = self._get(form, qualification, offset)
            entries.extend(page)
            if len(page) < PAGE_SIZE:
                return entries
            offset += len(page)
            if REQUEST_SLEEP_SECONDS > 0:
                time.sleep(REQUEST_SLEEP_SECONDS)

    def changes(self, window_start: datetime, window_end: datetime) -> dict[str, dict]:
        qualification = (
            f"'{CHG_START}' >= {format_helix_timestamp(window_start)} "
            f"AND '{CHG_START}' < {format_helix_timestamp(window_end)}"
        )
        logger.info("Helix change query: %s", qualification)
        changes = {}
        for entry in self._all(CHANGE_FORM, qualification):
            values = entry.get("values", {})
            change_id = _text(values.get(CHG_ID))
            if change_id:
                changes[change_id.upper()] = values
        return changes

    def tasks(self, change_ids: list[str]) -> list[dict]:
        tasks = []
        for start in range(0, len(change_ids), LOOKUP_BATCH):
            batch = change_ids[start:start + LOOKUP_BATCH]
            qualification = f"({' OR '.join(self.query.equals(TASK_PARENT, cid) for cid in batch)})"
            tasks.extend(entry.get("values", {}) for entry in self._all(TASK_FORM, qualification))
            if REQUEST_SLEEP_SECONDS > 0:
                time.sleep(REQUEST_SLEEP_SECONDS)
        return tasks

    def rows(self, window_start: datetime, window_end: datetime, classify) -> list[ChangeRow]:
        """Return one row per change task whose group maps to a CNE division."""
        changes = self.changes(window_start, window_end)
        rows = []
        for task in self.tasks(sorted(changes)):
            change_id = (_text(task.get(TASK_PARENT)) or "").upper()
            change = changes.get(change_id)
            group = _text(task.get(TASK_GROUP))
            division = classify(group)
            if change is None or division is None:
                continue
            rows.append(ChangeRow(
                request_id=change_id,
                task_id=_text(task.get(TASK_ID)) or "",
                division=division,
                assignee_group=group,
                assignee=_text(task.get(TASK_ASSIGNEE)),
                scheduled_start=parse_helix_datetime(change.get(CHG_START)),
                scheduled_end=parse_helix_datetime(change.get(CHG_END)),
                product_category=product_category(*(change.get(f) for f in CHG_PRODUCT_TIERS)),
                summary=_text(change.get(CHG_SUMMARY)) or _text(task.get(TASK_SUMMARY)),
                status=_text(task.get(TASK_STATUS)),
                status_reason=_text(task.get(TASK_REASON)),
                change_status=_text(change.get(CHG_STATUS)),
                source=self.name,
            ))
        logger.info("Helix changes: %d changes, %d CNE change tasks", len(changes), len(rows))
        return rows
