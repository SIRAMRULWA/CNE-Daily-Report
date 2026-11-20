# Author: Sihle Mrulwa
"""Delivery of CNE Changes report subscriptions (report_type = CNE_CHANGES).

Uses the existing subscription scheduler, claim/idempotency and delivery log;
only the report content differs from the Daily Report.
"""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from capabilities.change_reports import change_report_view, change_report_workbook
from capabilities.change_reports.repository import last_successful_refresh
from notifications.change_reports import attachment, html_body
from notifications.transport import configured_transport

logger = logging.getLogger(__name__)
ALL_DIVISIONS = "ALL"


def subscription_scope(subscription: dict) -> tuple[str | None, str]:
    """Return (division filter, label). division 'ALL' means every CNE division."""
    division = subscription.get("division")
    if not division or division.upper() == ALL_DIVISIONS:
        return None, "CNE"
    group = subscription.get("assignee_group")
    return division, f"{division} / {group}" if group else division


def send_change_subscription(subscription: dict, report_date, force: bool = False) -> str:
    from notifications import sender  # shared claim/finish helpers

    delivery = sender._claim(subscription["id"], report_date)
    if not delivery:
        return "already_processed"
    recipients = list(subscription["recipients"] or [])
    cc = list(subscription["cc_recipients"] or [])
    try:
        refreshed = last_successful_refresh()
        if not force and (
            refreshed is None
            or refreshed.astimezone(ZoneInfo(subscription["timezone"])).date() != report_date
        ):
            sender._finish(delivery["id"], "SKIPPED", recipients + cc,
                           error="A fresh successful CNE Changes refresh is not available")
            return "skipped"
        division, scope = subscription_scope(subscription)
        period = "week" if subscription.get("frequency") == "WEEKLY" else "day"
        filters = dict(report_date=report_date, period=period, division=division,
                       assignee_group=subscription.get("assignee_group"))
        view = change_report_view(**filters)
        filename, content, count = change_report_workbook(**filters)
        transport = configured_transport()
        label = "Weekly" if period == "week" else "Daily"
        message_id = transport.send(
            recipients, cc,
            f"CNE Changes Report ({label}) - {scope} - {report_date.isoformat()}",
            html_body(view, scope, filename),
            attachment(filename, content),
        )
        sender._finish(delivery["id"], "SENT", recipients + cc, count, transport.provider, message_id)
        return "sent"
    except Exception as exc:
        logger.exception("CNE Changes subscription %s failed", subscription["id"])
        sender._finish(delivery["id"], "FAILED", recipients + cc, error=str(exc)[:2000])
        return "failed"
