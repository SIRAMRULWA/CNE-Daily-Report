# Author: Sihle Mrulwa
"""Refresh the CNE Changes report from Helix (or from the staging fallback).

Run after the Daily Report pipeline:
    python -m capabilities.change_reports.refresh            # Helix, default window
    python -m capabilities.change_reports.refresh --source staging
The Daily Report pipeline and its tables are not touched.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from capabilities.change_reports import repository
from capabilities.change_reports.rules import window_days

logger = logging.getLogger(__name__)


def _classifier():
    """Map a task assignee group to its configured division (same rule as the Daily Report)."""
    from pipeline.division_groups import load_group_patterns
    from pipeline.transform import _classify_group

    patterns = load_group_patterns()

    def classify(group: str | None) -> str | None:
        division = _classify_group(group, patterns)
        return None if division in (None, "Unknown") else division

    return classify


def _window(now: datetime | None = None) -> tuple[datetime, datetime]:
    zone = ZoneInfo(os.getenv("WORKSPACE_TIMEZONE", "Africa/Johannesburg"))
    today = (now or datetime.now(zone)).astimezone(zone).date()
    back, ahead = window_days()
    start = datetime.combine(today - timedelta(days=back), time.min, tzinfo=zone)
    end = datetime.combine(today + timedelta(days=ahead + 1), time.min, tzinfo=zone)
    return start, end


def _source(name: str):
    if name == "staging":
        from capabilities.change_reports.staging_source import StagingChangeSource
        return StagingChangeSource()
    from capabilities.change_reports.helix_source import HelixChangeSource
    return HelixChangeSource()


def run(source_name: str = "helix", now: datetime | None = None) -> int:
    source = _source(source_name)
    if not source.is_configured():
        raise RuntimeError("Helix is not configured (HELIX_BASE_URL and credentials)")
    start, end = _window(now)
    refresh_id = repository.open_refresh(source.name, start.date(), (end - timedelta(days=1)).date())
    try:
        rows = source.rows(start, end, _classifier())
        loaded = repository.upsert(rows)
    except Exception as exc:
        repository.close_refresh(refresh_id, "FAILED", error=str(exc)[:2000])
        raise
    repository.close_refresh(refresh_id, "SUCCESS", loaded)
    logger.info("CNE Changes refresh complete: %d change tasks (%s to %s)", loaded, start.date(), end.date())
    return loaded


def main(argv=None) -> int:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s")
    parser = argparse.ArgumentParser(description="Refresh the CNE Changes report")
    parser.add_argument("--source", choices=["helix", "staging"],
                        default=os.getenv("CHANGE_REPORT_SOURCE", "helix"))
    args = parser.parse_args(argv)
    try:
        run(args.source)
    except Exception:
        logger.exception("CNE Changes refresh failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
