# Author: Sihle Mrulwa
"""Tests for the CNE Changes report (rules, Helix mapping, summary, Excel, email, delivery)."""

import unittest
from datetime import date, datetime
from io import BytesIO
from unittest.mock import MagicMock, patch

from openpyxl import load_workbook

from capabilities.change_reports import service, workbook
from capabilities.change_reports.helix_source import HelixChangeSource
from capabilities.change_reports.rules import ordered_statuses, product_category, time_window
from notifications.change_reports import html_body


def record(**overrides):
    values = {
        "division": "CDN", "assignee_group": "TRANSPORT:CDN", "request_id": "CRQ0H0000082741",
        "task_id": "TAS1", "scheduled_start": datetime(2026, 10, 29, 9, 0),
        "scheduled_end": datetime(2026, 10, 29, 17, 0), "time_window": "Day",
        "system_ci": "Change", "product_category": "Transport:CDN:Ops North",
        "summary": "Updating CPM filters in MTO", "assignee": "Tanya Matumba",
        "status": "Work In Progress", "status_reason": None, "change_status": None,
        "refreshed_at": None,
    }
    values.update(overrides)
    return values


class RuleTests(unittest.TestCase):
    def test_am_is_day_and_pm_is_night(self):
        self.assertEqual("Day", time_window(datetime(2026, 10, 29, 0, 0)))     # 12:00 AM
        self.assertEqual("Day", time_window(datetime(2026, 10, 29, 6, 0)))
        self.assertEqual("Day", time_window(datetime(2026, 10, 29, 11, 59)))   # 11:59 AM
        self.assertEqual("Night", time_window(datetime(2026, 10, 29, 12, 0)))  # 12:00 PM
        self.assertEqual("Night", time_window(datetime(2026, 10, 29, 14, 0)))  # 2:00 PM
        self.assertEqual("Night", time_window(datetime(2026, 10, 29, 23, 59)))
        self.assertEqual("Day", time_window(None))

    def test_category_1_joins_product_category_tiers(self):
        self.assertEqual("Transport:CDN:Ops South", product_category("Transport", "CDN", "Ops South"))
        self.assertEqual("Core Cloud", product_category("Core Cloud", None, " "))
        self.assertIsNone(product_category(None, "", None))

    def test_statuses_are_kept_exactly_and_ordered(self):
        self.assertEqual(
            ["Assigned", "Work In Progress", "Closed", "Cancelled", "Scheduled"],
            ordered_statuses(["Closed", "Scheduled", "Assigned", "Cancelled", "Work In Progress", None]),
        )


class HelixSourceTests(unittest.TestCase):
    def test_rows_join_change_and_task_and_keep_only_cne_groups(self):
        source = HelixChangeSource(client=MagicMock())
        change = {"values": {
            "Infrastructure Change ID": "CRQ0H0000082741",
            "Scheduled Start Date": "2026-10-29T19:30:00", "Scheduled End Date": "2026-10-29T23:00:00",
            "Description": "Updating CPM filters in MTO", "Change Request Status": "Scheduled",
            "Product Cat Tier 1(2)": "Transport", "Product Cat Tier 2 (2)": "CDN",
            "Product Cat Tier 3 (2)": "Ops North",
        }}
        tasks = [
            {"values": {"RootRequestID": "CRQ0H0000082741", "Task ID": "TAS1", "Assignee Group": "TRANSPORT:CDN",
                        "Assignee": "Tanya Matumba", "Status": "Work In Progress"}},
            {"values": {"RootRequestID": "CRQ0H0000082741", "Task ID": "TAS2", "Assignee Group": "Not CNE",
                        "Assignee": "Someone", "Status": "Assigned"}},
        ]
        source._all = MagicMock(side_effect=lambda form, q: [change] if "Scheduled Start Date" in q else tasks)
        rows = source.rows(datetime(2026, 10, 29), datetime(2026, 10, 30),
                           lambda g: "CDN" if g == "TRANSPORT:CDN" else None)
        self.assertEqual(1, len(rows))
        row = rows[0]
        self.assertEqual(("CRQ0H0000082741", "TAS1", "CDN", "TRANSPORT:CDN"),
                         (row.request_id, row.task_id, row.division, row.assignee_group))
        self.assertEqual("Transport:CDN:Ops North", row.product_category)
        self.assertEqual("Work In Progress", row.status)       # task status, as recorded
        self.assertEqual("Scheduled", row.change_status)
        self.assertEqual("Night", row.time_window)              # starts 19:30 (PM)
        self.assertEqual("Updating CPM filters in MTO", row.summary)


class SummaryTests(unittest.TestCase):
    def test_summary_counts_by_division_group_time_and_status(self):
        rows = [
            record(),
            record(request_id="CRQ2", status="Assigned", time_window="Night"),
            record(division="INTSS", assignee_group="Appl:TSS Operational Support:OSS", status="Assigned"),
        ]
        result = service.summarise(rows, ["INTSS", "NSD", "CDN", "CVDI"])
        self.assertEqual(3, result["kpis"]["total_changes"])
        self.assertEqual(2, result["kpis"]["day_changes"])
        self.assertEqual(1, result["kpis"]["night_changes"])
        self.assertEqual({"Assigned": 2, "Work In Progress": 1}, result["kpis"]["by_status"])
        by_division = {block["division"]: block for block in result["breakdown"]}
        self.assertEqual(0, by_division["NSD"]["total"])        # empty divisions still listed
        cdn = by_division["CDN"]["groups"][0]["rows"]
        self.assertEqual(2, cdn["Total"]["total"])
        self.assertEqual(1, cdn["Night"]["Assigned"])

    def test_week_window_is_monday_to_sunday(self):
        selected, start, end = service.date_window(date(2026, 10, 29), "week")
        self.assertEqual((date(2026, 10, 26), date(2026, 11, 1)), (start, end))


class WorkbookTests(unittest.TestCase):
    def test_workbook_has_report_columns_existing_styling_and_group_sheets(self):
        content = workbook.build([record(), record(assignee_group="TRANSPORT:CDN NORTH", request_id="CRQ3",
                                                    status="Assigned")])
        book = load_workbook(BytesIO(content))
        self.assertEqual(["All Changes", "TRANSPORT-CDN", "TRANSPORT-CDN NORTH"], book.sheetnames)
        sheet = book["All Changes"]
        self.assertEqual(
            ["Division", "Date", "Time", "# Change Number", "System(CI's)", "Category 1",
             "Department", "Change Description", "Implementer", "Status"],
            [cell.value for cell in sheet[1]],
        )
        self.assertTrue(sheet["A1"].fill.fgColor.rgb.endswith("E60000"))   # existing red header
        self.assertEqual("Thursday 29 October 2026", sheet["B2"].value)
        self.assertEqual("Change", sheet["E2"].value)
        self.assertEqual("Work In Progress", sheet["J2"].value)
        self.assertEqual("A2", sheet.freeze_panes)

    def test_file_name(self):
        self.assertEqual("cne-changes-cne-2026-10-29.xlsx", workbook.filename(date(2026, 10, 29), "day"))
        self.assertEqual("cne-changes-cdn-week-2026-10-26.xlsx",
                         workbook.filename(date(2026, 10, 26), "week", "CDN"))


class EmailTests(unittest.TestCase):
    def test_email_uses_daily_report_template_with_changes_content(self):
        rows = [record(), record(request_id="CRQ2", status="Closed", time_window="Night")]
        view = {"period": "day", "date_from": "2026-10-29", "date_to": "2026-10-29",
                **service.summarise(rows, ["CDN"])}
        body = html_body(view, "CNE", "cne-changes-cne-2026-10-29.xlsx")
        for text in ("CNE Changes Report", "Changes Breakdown", "Total Changes", "Day Changes",
                     "Night Changes", "Closed Changes", "TRANSPORT:CDN", "WORK IN PROGRESS",
                     "cid:vodacom-logo", "ATTACHED", "Thursday, 29 October 2026"):
            self.assertIn(text, body)


class DeliveryTests(unittest.TestCase):
    def test_daily_report_subscriptions_keep_the_existing_path(self):
        from notifications import sender
        with patch.object(sender, "_claim", return_value=None) as claim, \
                patch("notifications.change_sender.send_change_subscription") as changes:
            self.assertEqual("already_processed", sender.send_subscription({"id": 1}, date(2026, 10, 29)))
            claim.assert_called_once()
            changes.assert_not_called()

    def test_cne_changes_subscriptions_use_the_changes_sender(self):
        from notifications import sender
        with patch("notifications.change_sender.send_change_subscription", return_value="sent") as changes:
            result = sender.send_subscription({"id": 2, "report_type": "CNE_CHANGES"}, date(2026, 10, 29))
        self.assertEqual("sent", result)
        changes.assert_called_once()

    def test_subscription_payload_defaults_to_daily_report(self):
        from api.routers.report_emails import SubscriptionPayload
        payload = SubscriptionPayload(name="x", division="CDN", recipients=["a@vodacom.co.za"])
        self.assertEqual("DAILY_REPORT", payload.report_type)
        changes = SubscriptionPayload(name="x", division="ALL", recipients=["a@vodacom.co.za"],
                                      report_type="CNE_CHANGES", attachment_format="CSV")
        self.assertEqual("XLSX", changes.attachment_format)

    def test_all_divisions_scope(self):
        from notifications.change_sender import subscription_scope
        self.assertEqual((None, "CNE"), subscription_scope({"division": "ALL"}))
        self.assertEqual(("CDN", "CDN / TRANSPORT:CDN"),
                         subscription_scope({"division": "CDN", "assignee_group": "TRANSPORT:CDN"}))


if __name__ == "__main__":
    unittest.main()
