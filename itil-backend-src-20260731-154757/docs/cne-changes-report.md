# CNE Changes Report

Author: Sihle Mrulwa

The CNE Changes report lists the changes scheduled for a day or a week, by
division and department, with each change's Helix status exactly as Helix
records it. It is delivered three ways, all in the same style as the existing
reports:

- **Page:** Reports > CNE Changes (Day / Week)
- **Excel:** the Excel button on the page, and the email attachment
- **Email:** a Report Emails subscription with Report = CNE Changes

The feature is an addition. The Daily Report pipeline, its tables, screens,
emails and Excel files are unchanged.

## 1. Report fields

| # | Column | Source | Rule |
| --- | --- | --- | --- |
| 1 | Division | Division mapping of the task assignee group (`config.division_groups`) | Same mapping as the Daily Report; unmapped groups are left out |
| 2 | Date | Change scheduled start date (`CHG:Infrastructure Change`) | Shown as e.g. `Thursday 29 October 2026` |
| 3 | Time | Change scheduled start time | **AM = Day, PM = Night** (see section 2) |
| 4 | # Change Number | Change ID (`Infrastructure Change ID`, CRQ...) | |
| 5 | System(CI's) | Fixed value | Always `Change` for now |
| 6 | Category 1 | Change Product category tiers 1-3 | Joined with `:`, e.g. `Transport:CDN:Ops North` |
| 7 | Department | Task assignee group (`TMS:Task` `Assignee Group`) | |
| 8 | Change Description | Change summary (`Description`) | Falls back to the task summary |
| 9 | Implementer | Task assignee (`TMS:Task` `Assignee`) | |
| 10 | Status | Task status (`TMS:Task` `Status`) | **Exactly as recorded in Helix**, no renaming |

One row is shown per change task. A change with tasks in two CNE groups
appears once under each group.

## 2. Day and Night (confirmed rule)

The Time column comes from the **AM/PM of the change's scheduled start**, in
workspace time (Africa/Johannesburg):

| Scheduled start | Time |
| --- | --- |
| **AM**: 00:00-11:59 (12:00 AM to 11:59 AM) | **Day** |
| **PM**: 12:00-23:59 (12:00 PM to 11:59 PM) | **Night** |

Examples: 09:00 = Day, 11:59 = Day, 12:00 = Night, 14:00 = Night, 22:00 = Night.
A change with no scheduled start is shown as Day.

The rule lives in one function, `time_window()` in
`capabilities/change_reports/rules.py`; the page, Excel and email all use the
stored result. Each refresh recalculates it for every change in the window.

## 3. Which changes are included

- **Daily view:** changes whose scheduled start is on the selected date.
- **Weekly view:** changes whose scheduled start is Monday to Sunday of the
  week containing the selected date.
- Only change tasks whose assignee group is mapped to a CNE division.
- Every Helix status is included (Staged, Assigned, Pending, Work In Progress,
  Closed, Cancelled, and any other status Helix returns).

Status colours use the existing report palette:

| Status | Colour |
| --- | --- |
| Assigned | green |
| Work In Progress | amber |
| Pending | purple |
| Closed | teal |
| Cancelled | red |
| Staged and any other status | grey |

## 4. How the data flows

```text
cron 07:10  deploy/run-change-report.sh
  -> python -m capabilities.change_reports.refresh
       1. Helix CHG:Infrastructure Change: changes with scheduled start in the window
       2. Helix TMS:Task: the tasks of those changes
       3. keep tasks in mapped CNE groups; work out Day/Night and Category 1
  -> reporting.change_report_records    (upsert, one row per change task)
  -> reporting.change_report_refreshes  (one row per run: status, rows, errors)

API    GET /api/v1/change-reports          -> page data
       GET /api/v1/change-reports/export   -> Excel workbook
Email  Report Emails scheduler -> notifications/change_sender.py
```

- The refresh calls the Helix REST API directly, with the same Helix login,
  proxy and certificate settings as the Daily Report pipeline.
- Refresh window: 7 days back to 7 days ahead of today (scheduled start).
  Each run updates the latest Helix values; past days keep the last status seen.
- It runs separately from `run-pipeline.sh`, so a failure in one never affects
  the other.
- Fallback: `CHANGE_REPORT_SOURCE=staging` reads the change tasks the Daily
  Report pipeline already loaded (`staging.raw_changes`) instead of calling
  Helix. Category 1 is then filled only if the Product category fields are in
  the stored Helix payload.

## 5. Files added and changed

### Added

| File | Purpose |
| --- | --- |
| `capabilities/change_reports/rules.py` | Day/Night (AM/PM), Category 1, status order, refresh window |
| `capabilities/change_reports/helix_source.py` | Reads changes and tasks from the Helix REST API |
| `capabilities/change_reports/staging_source.py` | Fallback source from `staging.raw_changes` |
| `capabilities/change_reports/repository.py` | Database reads and writes |
| `capabilities/change_reports/refresh.py` | Refresh job (command line) |
| `capabilities/change_reports/service.py` | Page payload: totals, breakdown, records |
| `capabilities/change_reports/workbook.py` | Excel workbook in the existing attachment style |
| `capabilities/change_reports/__init__.py` | Package exports |
| `api/routers/change_reports.py` | API endpoints |
| `notifications/change_reports.py` | Email body (Daily Report email template) |
| `notifications/change_sender.py` | Sends CNE Changes subscriptions |
| `sql/migrations/V002__add_cne_change_report.sql` | New tables and `report_type` on subscriptions |
| `deploy/run-change-report.sh` | Script for the refresh cron job |
| `tests/test_change_reports.py` | Tests for the feature |
| `docs/cne-changes-report.md` | This document |
| Frontend `src/app/changes/page.tsx`, `layout.tsx` | Reports > CNE Changes page |

### Changed (additions only; existing behaviour unchanged)

| File | Change |
| --- | --- |
| `api/v1/router.py`, `api/app.py` | Register the two new endpoints and their tag |
| `api/routers/report_emails.py` | Optional `report_type` on subscriptions (default `DAILY_REPORT`) |
| `capabilities/report_delivery/repository.py`, `service.py` | Store `report_type`; allow division `ALL` for CNE Changes |
| `notifications/sender.py` | CNE Changes subscriptions go to `change_sender.py`; Daily Report path unchanged |
| `deploy/crontab.example` | 07:10 refresh line |
| `tests/test_api_contract.py` | Endpoint count 44 -> 46 |
| Frontend `AppShell.tsx` | "CNE Changes" in the Reports menu |
| Frontend `lib/api.ts`, `types/index.ts` | API client and types |
| Frontend `admin/report-emails/page.tsx` | Report choice: Daily Report or CNE Changes |

The migration file has no author line on purpose: the migration runner stores a
checksum of each applied migration, and any edit after it has run stops the
backend from starting. Never edit an applied migration.

## 6. Database

`V002__add_cne_change_report.sql` adds:

- `reporting.change_report_records`: one row per change task (key:
  `request_id`, `task_id`), with all report columns plus `scheduled_end`,
  `status_reason`, `change_status`, `source`, `first_seen_at`, `refreshed_at`.
- `reporting.change_report_refreshes`: one row per refresh run.
- `config.report_email_subscriptions.report_type`: `DAILY_REPORT` (default,
  all existing subscriptions) or `CNE_CHANGES`.

It is applied automatically by `python -m app_core.migrations` (run by
`deploy/start-api.sh` on every start).

## 7. API

Both endpoints need a logged-in user with at least the Read-only role.

`GET /api/v1/change-reports`

| Parameter | Values |
| --- | --- |
| `report_date` | Date (default: today) |
| `period` | `day` (default) or `week` (Monday to Sunday) |
| `division` | e.g. `CDN` |
| `assignee_group` | Department, e.g. `TRANSPORT:CDN` |
| `status` | Helix status text, e.g. `Assigned` |
| `time_window` | `Day` or `Night` |

Returns the date window, `statuses` (in display order), `kpis` (total, day,
night, count per status, division and group counts), `breakdown` (per
division, per group: Total / Day / Night counts per status), `records` (the 10
report columns plus extra fields) and `last_refreshed_at`.

`GET /api/v1/change-reports/export` takes the same parameters and returns the
Excel file, named e.g. `cne-changes-cne-2026-10-29.xlsx` or
`cne-changes-cdn-week-2026-10-26.xlsx`.

## 8. Page (Reports > CNE Changes)

Same layout and components as the Daily Report page:

- Header: Day / Week buttons, date picker, Print, Excel, Refresh.
- Cards: Total Changes, Day Changes (AM), Night Changes (PM), Closed, Assignee Groups.
- Status split bar: count per Helix status; click one to filter.
- Filters: Division and Assignee Group; active status and time filters show
  as removable chips.
- Changes Breakdown: one card per division; per group, rows Total / Day (AM) /
  Night (PM) against each status. Click a number to filter the records.
- Change Records: the 10 report columns.

## 9. Excel

Same styling as the existing Daily Report attachment: red header row with
white bold text, rows tinted by status, frozen header and filters.

- Sheet "All Changes": every change in the period.
- One sheet per department (assignee group), as the Daily Report does per group.
- Columns: the 10 report columns in order.

## 10. Email

Create a subscription on **Report Emails** with **Report = CNE Changes**:

- **Division:** a division, or `All divisions (CNE)` for one CNE-wide report.
- **Daily** subscriptions send the selected day; **Weekly** subscriptions send
  Monday to Sunday of the send week.
- The body uses the Daily Report email template: Total / Day (AM) / Night (PM)
  tiles, a Closed Changes tile and one table per group. The attachment is the
  same workbook as the page's Excel button.
- Set the send time after the 07:10 refresh. A subscription is skipped (and
  logged as skipped) when no successful refresh ran that day.
- Delivery history, retries and the approval switch
  (`REPORT_EMAIL_AUTOMATION_APPROVED`) are the existing ones.
- "Send now" is available for Daily Report subscriptions only.

## 11. Configuration

All optional; defaults are the standard Helix field names.

| Variable | Default |
| --- | --- |
| `CHANGE_REPORT_SOURCE` | `helix` (or `staging`) |
| `CHANGE_REPORT_LOOKBACK_DAYS` / `CHANGE_REPORT_LOOKAHEAD_DAYS` | `7` / `7` |
| `CHANGE_REPORT_CHG_ID_FIELD` | `Infrastructure Change ID` |
| `CHANGE_REPORT_CHG_START_FIELD` / `CHANGE_REPORT_CHG_END_FIELD` | `Scheduled Start Date` / `Scheduled End Date` |
| `CHANGE_REPORT_CHG_SUMMARY_FIELD` | `Description` |
| `CHANGE_REPORT_CHG_STATUS_FIELD` | `Change Request Status` |
| `CHANGE_REPORT_PRODUCT_TIER1_FIELD` / `TIER2_FIELD` / `TIER3_FIELD` | `Product Cat Tier 1(2)` / `Product Cat Tier 2 (2)` / `Product Cat Tier 3 (2)` |
| `CHANGE_REPORT_TASK_FORM` | `TMS:Task` |
| `CHANGE_REPORT_TASK_PARENT_FIELD` | `RootRequestID` |
| `CHANGE_REPORT_TASK_ID_FIELD` / `GROUP_FIELD` / `ASSIGNEE_FIELD` | `Task ID` / `Assignee Group` / `Assignee` |
| `CHANGE_REPORT_TASK_STATUS_FIELD` / `REASON_FIELD` / `SUMMARY_FIELD` | `Status` / `StatusReasonSelection` / `Summary` |

Confirm the Product category field names against one real Helix change
before go-live.

## 12. Deployment

1. Deploy the backend release as usual. `start-api.sh` applies migration V002.
2. Add the `run-change-report.sh` line from `deploy/crontab.example` (07:10).
3. Rebuild and deploy the frontend so Reports > CNE Changes appears.
4. Run the first refresh by hand and check the result:
   `podman exec itil-backend-api bash /app/deploy/run-change-report.sh`
5. Create CNE Changes email subscriptions on Report Emails (sent after 07:10).

## 13. Testing

```bash
python -m pytest -q tests/test_change_reports.py   # feature tests
python -m pytest -q                                # whole backend suite
python -m capabilities.change_reports.refresh       # live refresh from Helix
```

The tests cover the AM/PM rule (including 11:59 and 12:00), Category 1, status
ordering, the Helix change/task join, the division/group/time/status counts,
the Excel columns and styling, the email content, and that Daily Report
subscriptions still use the existing email path.

## 14. Decisions

| Decision | Choice |
| --- | --- |
| Look and feel | Same UI as the existing reports (Daily Report page, email template and Excel style) |
| Fields | The 10 columns of the CNE Changes report |
| Day / Night | From the AM/PM of the scheduled start: AM = Day, PM = Night (confirmed 2026-11-20) |
| Status | Helix status exactly as recorded; no renaming |
| System(CI's) | Fixed `Change` for now |
| Category 1 | Change Product category |
| Department / Implementer | Task assignee group / task assignee |
| Email | Summary in the body; full detail in the Excel attachment |
| Existing system | Unchanged; the report is a separate addition |
