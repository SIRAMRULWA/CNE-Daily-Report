# Author: Sihle Mrulwa
"""Fallback source: change tasks the existing Daily Report pipeline already loaded.

Used when Helix is not reachable, for file-based ingestion, and for testing.
It reads staging.raw_changes without changing it. Product category is taken
from the stored Helix payload when present.
"""

from __future__ import annotations

from datetime import datetime

from capabilities.change_reports.helix_source import CHG_PRODUCT_TIERS
from capabilities.change_reports.rules import ChangeRow, product_category
from pipeline.db import run_query


class StagingChangeSource:
    name = "staging"

    def is_configured(self) -> bool:
        return True

    def rows(self, window_start: datetime, window_end: datetime, classify) -> list[ChangeRow]:
        records = run_query(
            """
            SELECT request_id, task_id, assignee_group, assignee,
                   scheduled_start AT TIME ZONE current_setting('TimeZone') AS scheduled_start,
                   scheduled_end AT TIME ZONE current_setting('TimeZone') AS scheduled_end,
                   summary, status, status_reason, raw_payload
            FROM staging.raw_changes
            WHERE UPPER(request_id) LIKE 'CRQ%%'
              AND NOT COALESCE(deleted, FALSE)
              AND scheduled_start AT TIME ZONE current_setting('TimeZone') >= %s
              AND scheduled_start AT TIME ZONE current_setting('TimeZone') < %s
            """,
            # The pipeline stores workspace wall-clock times; read them back unchanged.
            (window_start.replace(tzinfo=None), window_end.replace(tzinfo=None)),
        )
        rows = []
        for record in records:
            division = classify(record["assignee_group"])
            if division is None:
                continue
            payload = record.get("raw_payload") or {}
            start = record["scheduled_start"]
            end = record["scheduled_end"]
            rows.append(ChangeRow(
                request_id=record["request_id"],
                task_id=record["task_id"] or "",
                division=division,
                assignee_group=record["assignee_group"],
                assignee=record["assignee"],
                scheduled_start=start,
                scheduled_end=end,
                product_category=product_category(*(payload.get(f) for f in CHG_PRODUCT_TIERS)),
                summary=record["summary"],
                status=record["status"],
                status_reason=record["status_reason"],
                change_status=None,
                source=self.name,
            ))
        return rows

