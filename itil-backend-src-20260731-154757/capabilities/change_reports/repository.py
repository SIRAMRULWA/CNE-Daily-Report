# Author: Sihle Mrulwa
"""PostgreSQL access for the CNE Changes report."""

from __future__ import annotations

from datetime import date, datetime

import psycopg2.extras

from capabilities.change_reports.rules import SYSTEM_CI, ChangeRow
from pipeline.db import get_cursor, run_query

UPSERT_SQL = """
    INSERT INTO reporting.change_report_records (
        request_id, task_id, division, assignee_group, assignee, scheduled_start,
        scheduled_end, time_window, system_ci, product_category, summary, status,
        status_reason, change_status, source, refreshed_at
    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW())
    ON CONFLICT (request_id, task_id) DO UPDATE SET
        division = EXCLUDED.division,
        assignee_group = EXCLUDED.assignee_group,
        assignee = EXCLUDED.assignee,
        scheduled_start = EXCLUDED.scheduled_start,
        scheduled_end = EXCLUDED.scheduled_end,
        time_window = EXCLUDED.time_window,
        system_ci = EXCLUDED.system_ci,
        product_category = COALESCE(EXCLUDED.product_category, reporting.change_report_records.product_category),
        summary = EXCLUDED.summary,
        status = EXCLUDED.status,
        status_reason = EXCLUDED.status_reason,
        change_status = COALESCE(EXCLUDED.change_status, reporting.change_report_records.change_status),
        source = EXCLUDED.source,
        refreshed_at = NOW()
"""

RECORD_COLUMNS = """
    division, assignee_group, request_id, task_id, scheduled_start, scheduled_end,
    time_window, system_ci, product_category, summary, assignee, status,
    status_reason, change_status, refreshed_at
"""

ACTIVE_SCOPE_SQL = """EXISTS (
    SELECT 1 FROM config.division_groups configured
    WHERE configured.division = r.division
      AND configured.assignee_group = r.assignee_group
      AND configured.active AND NOT configured.deleted
)"""


def open_refresh(source: str, window_start: date, window_end: date) -> int:
    with get_cursor() as cur:
        cur.execute(
            """INSERT INTO reporting.change_report_refreshes (source, window_start, window_end)
               VALUES (%s, %s, %s) RETURNING id""",
            (source, window_start, window_end),
        )
        return cur.fetchone()["id"]


def close_refresh(refresh_id: int, status: str, rows_loaded: int = 0, error: str | None = None) -> None:
    with get_cursor() as cur:
        cur.execute(
            """UPDATE reporting.change_report_refreshes
               SET finished_at = NOW(), status = %s, rows_loaded = %s, error_message = %s
               WHERE id = %s""",
            (status, rows_loaded, error, refresh_id),
        )


def upsert(rows: list[ChangeRow]) -> int:
    if not rows:
        return 0
    values = [
        (r.request_id, r.task_id, r.division, r.assignee_group, r.assignee,
         r.scheduled_start, r.scheduled_end, r.time_window, SYSTEM_CI,
         r.product_category, r.summary, r.status, r.status_reason,
         r.change_status, r.source)
        for r in rows
    ]
    with get_cursor() as cur:
        psycopg2.extras.execute_batch(cur, UPSERT_SQL, values, page_size=200)
    return len(values)


def last_successful_refresh() -> datetime | None:
    rows = run_query(
        "SELECT MAX(finished_at) AS finished_at FROM reporting.change_report_refreshes WHERE status = 'SUCCESS'"
    )
    return rows[0]["finished_at"] if rows else None


def records(start: date, end: date, division: str | None = None,
            assignee_group: str | None = None, status: str | None = None,
            time_window: str | None = None) -> list[dict]:
    """Change tasks whose scheduled start falls on start..end (inclusive)."""
    conditions = ["r.scheduled_start >= %s", "r.scheduled_start < (%s::date + 1)", ACTIVE_SCOPE_SQL]
    params: list = [start, end]
    for column, value in (("division", division), ("assignee_group", assignee_group),
                          ("status", status), ("time_window", time_window)):
        if value:
            conditions.append(f"r.{column} = %s")
            params.append(value)
    return run_query(
        f"""
        SELECT {RECORD_COLUMNS}
        FROM reporting.change_report_records r
        WHERE {' AND '.join(conditions)}
        ORDER BY
            CASE r.division WHEN 'INTSS' THEN 1 WHEN 'NSD' THEN 2 WHEN 'CDN' THEN 3 WHEN 'CVDI' THEN 4 ELSE 99 END,
            r.division, r.scheduled_start::date, r.assignee_group, r.request_id, r.task_id
        """,
        tuple(params),
    )
