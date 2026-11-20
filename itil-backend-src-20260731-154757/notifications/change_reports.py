# Author: Sihle Mrulwa
"""CNE Changes report email body and attachment.

The body reuses the approved Daily Report email template (notifications/reports.py
html_body): red top line, logo, scope badge, date line, outlined tiles, one table
per assignee group, attachment card and footer. The attachment uses the existing
XLSX styling with the CNE Changes columns.
"""

from __future__ import annotations

import html
from datetime import date, datetime

from capabilities.change_reports.workbook import status_colours
from notifications.transport import Attachment

TIME_BANDS = (
    ("Total", "Total Changes", "#EDF7ED", "#0A7A0A"),
    ("Day", "Day (AM)", "#EEF4FF", "#0057A8"),
    ("Night", "Night (PM)", "#F4EAF7", "#6A1B75"),
)


def _pct(value: int, total: int) -> str:
    return f"{(value / total * 100):.1f}%" if total else "0.0%"


def _period_label(view: dict) -> str:
    start = date.fromisoformat(view["date_from"])
    end = date.fromisoformat(view["date_to"])
    if view["period"] == "week":
        return f"Week of {start.strftime('%d %B %Y')} to {end.strftime('%d %B %Y')}"
    return start.strftime("%A, %d %B %Y")


def html_body(view: dict, scope: str, filename: str) -> str:
    """Return the Outlook-safe CNE Changes email body for one report view."""
    kpis = view["kpis"]
    statuses = view["statuses"]
    total = kpis["total_changes"]
    closed = kpis["by_status"].get("Closed", 0)
    generated = datetime.now()
    heads = "".join(
        f'<th align="right" style="padding:8px 10px;font-size:9px;color:#5C5C5C">{html.escape(s.upper())}</th>'
        for s in statuses
    )
    group_blocks = ""
    for division in view["breakdown"]:
        for group in division["groups"]:
            rows = ""
            for band, label, background, colour in TIME_BANDS:
                counts = group["rows"][band]
                cells = "".join(
                    f'<td align="right" style="padding:9px 10px;border-bottom:1px solid #eeeeee;font-size:11px;font-weight:bold;color:{colour}">{counts.get(s, 0)}</td>'
                    for s in statuses
                ) + f'<td align="right" style="padding:9px 10px;border-bottom:1px solid #eeeeee;font-size:11px;font-weight:bold;color:{colour}">{counts["total"]}</td>'
                rows += f'<tr style="background:{background}"><td style="padding:9px 10px;border-bottom:1px solid #eeeeee;font-size:10px;font-weight:bold;color:{colour}">{label}</td>{cells}</tr>'
            group_blocks += f"""<tr><td style="padding:18px 0 6px;font-size:12px;font-weight:bold;color:#1A1A1A">{html.escape(group['assignee_group'])} <span style="font-weight:normal;color:#737373">&bull; {html.escape(division['division'])}</span></td></tr>
        <tr><td><table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="border:1px solid #E5E5E5;border-collapse:collapse">
          <tr style="background:#F5F5F5"><th align="left" style="padding:8px 10px;font-size:9px;color:#5C5C5C;text-transform:uppercase">Time</th>{heads}<th align="right" style="padding:8px 10px;font-size:9px;color:#5C5C5C">TOTAL</th></tr>
          {rows}</table></td></tr>"""
    if not group_blocks:
        group_blocks = '<tr><td style="padding:14px 0;font-size:11px;color:#737373">No changes are scheduled for this period.</td></tr>'
    title_period = "Weekly" if view["period"] == "week" else "Daily"
    return f"""<!doctype html><html><body style="margin:0;background:#F3F5F7;padding:24px 8px;color:#1A1A1A">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="width:100%;max-width:760px;margin:0 auto;background:#FFFFFF;border-collapse:collapse;font-family:Arial,'Segoe UI',sans-serif;color:#1A1A1A">
      <tr><td style="height:6px;background:#e60000;font-size:0;line-height:0">&nbsp;</td></tr>
      <tr><td style="padding:24px 30px 18px;border-bottom:1px solid #e5e5e5"><table role="presentation" width="100%"><tr>
        <td width="58"><img src="cid:vodacom-logo" width="46" height="46" alt="Vodacom" style="display:block;width:46px;height:46px;border:0"></td>
        <td><div style="font-size:19px;font-weight:bold">CNE Changes Report</div><div style="font-size:11px;color:#737373;margin-top:4px">{title_period} Reports &bull; Official reporting snapshot</div></td>
        <td align="right"><span style="display:inline-block;background:#fff0f0;color:#cc0000;border:1px solid #f5b8b8;border-radius:14px;padding:5px 10px;font-size:10px;font-weight:bold">{html.escape(scope)}</span></td>
      </tr></table></td></tr>
      <tr><td style="padding:24px 30px 8px"><div style="font-size:11px;color:#737373;text-transform:uppercase;letter-spacing:.7px;font-weight:bold">{_period_label(view)}</div><div style="font-size:22px;font-weight:bold;margin-top:6px">Changes Breakdown</div><p style="font-size:12px;line-height:1.6;color:#525252;margin:8px 0 0">Official {html.escape(scope)} changes snapshot, grouped by assignee group and Helix status. The attached XLSX file contains the complete change-level data.</p></td></tr>
      <tr><td style="padding:18px 30px 8px"><table role="presentation" width="100%"><tr>
        <td width="32%" style="padding:14px 12px;background:#EDF7ED;border:1px solid #B8DFB8"><div style="font-size:9px;color:#0A7A0A;text-transform:uppercase;font-weight:bold">Total Changes</div><div style="font-size:25px;font-weight:bold;color:#0A7A0A;margin-top:5px">{total}</div><div style="font-size:9px;color:#0A7A0A;margin-top:3px">Across {kpis['division_count']} divisions &bull; {kpis['assignee_group_count']} groups</div></td><td width="2%">&nbsp;</td>
        <td width="32%" style="padding:14px 12px;background:#EEF4FF;border:1px solid #B8CEFF"><div style="font-size:9px;color:#0057A8;text-transform:uppercase;font-weight:bold">Day Changes</div><div style="font-size:25px;font-weight:bold;color:#0057A8;margin-top:5px">{kpis['day_changes']}</div><div style="font-size:9px;color:#0057A8;margin-top:3px">{_pct(kpis['day_changes'], total)} &bull; start AM (00:00&ndash;11:59)</div></td><td width="2%">&nbsp;</td>
        <td width="32%" style="padding:14px 12px;background:#F4EAF7;border:1px solid #DDBFE6"><div style="font-size:9px;color:#6A1B75;text-transform:uppercase;font-weight:bold">Night Changes</div><div style="font-size:25px;font-weight:bold;color:#6A1B75;margin-top:5px">{kpis['night_changes']}</div><div style="font-size:9px;color:#6A1B75;margin-top:3px">{_pct(kpis['night_changes'], total)} &bull; start PM (12:00&ndash;23:59)</div></td>
      </tr></table></td></tr>
      <tr><td style="padding:4px 30px 8px"><table role="presentation" width="100%"><tr>
        <td style="padding:14px 12px;background:#EAF7F4;border:1px solid #A8DCD3"><div style="font-size:9px;color:#007C6C;text-transform:uppercase;font-weight:bold">Closed Changes</div><div style="font-size:25px;font-weight:bold;color:#007C6C;margin-top:5px">{closed}</div><div style="font-size:9px;color:#007C6C;margin-top:3px">Helix status: Closed &bull; {_period_label(view)}</div></td>
      </tr></table></td></tr>
      <tr><td style="padding:8px 30px 18px"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">{group_blocks}</table></td></tr>
      <tr><td style="padding:18px 30px"><table role="presentation" width="100%" style="background:#fafafa;border:1px solid #e5e5e5"><tr><td style="padding:14px"><div style="font-size:11px;font-weight:bold">{html.escape(filename)}</div><div style="font-size:9px;color:#737373;margin-top:3px">XLSX attachment &bull; Complete change-level snapshot &bull; {total} records</div></td><td align="right" style="padding:14px;font-size:9px;color:#0a7a0a;font-weight:bold">ATTACHED</td></tr></table></td></tr>
      <tr><td style="padding:18px 30px 24px;border-top:1px solid #e5e5e5"><p style="margin:0;font-size:10px;line-height:1.55;color:#737373">This is an automated operational report generated from the CNE Changes snapshot. Please do not reply to this mailbox. For data queries, contact the INTSS Service Delivery team.</p><table role="presentation" width="100%" style="margin-top:16px"><tr><td style="font-size:10px;font-weight:bold;color:#e60000">Vodacom Core Operations Reporting</td><td align="right" style="font-size:9px;color:#9a9a9a">Report ID: {html.escape(scope)}-CHANGES-{generated.strftime('%Y%m%d-%H%M')}</td></tr></table></td></tr>
    </table></body></html>"""


def attachment(filename: str, content: bytes) -> Attachment:
    return Attachment(filename, content, "application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet")


__all__ = ["html_body", "attachment", "status_colours"]
