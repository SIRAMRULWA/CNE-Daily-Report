# CNE Changes Report

The CNE Changes report lists the changes scheduled for a day or a week, by
division and department, with the Helix status exactly as Helix records it.
It is an addition: the Daily Report pipeline, tables, screens and emails are
unchanged.

## Report fields

| Column | Source |
| --- | --- |
| Division | Division mapping of the task assignee group (`config.division_groups`) |
| Date | Change scheduled start date |
| Time | Day = scheduled start 06:00–17:59; Night = 18:00–05:59 (workspace time) |
| # Change Number | Change ID (CRQ...) |
| System(CI's) | Fixed: `Change` |
| Category 1 | Change Product category tiers joined with `:` (e.g. `Transport:CDN:Ops North`) |
| Department | Task assignee group |
| Change Description | Change summary (falls back to the task summary) |
| Implementer | Task assignee |
| Status | Task status, exactly as recorded in Helix |

Daily view = changes whose scheduled start is on the selected date. Weekly view
= scheduled start Monday to Sunday of the selected week. Only tasks whose group
is mapped to a CNE division are included.

## Data flow

```text
cron 07:10  deploy/run-change-report.sh
  -> python -m capabilities.change_reports.refresh
       Helix CHG:Infrastructure Change (scheduled start in window)
       + Helix TMS:Task for those changes
  -> reporting.change_report_records   (upsert, one row per change task)
  -> reporting.change_report_refreshes (one row per run)
API  GET /api/v1/change-reports, GET /api/v1/change-reports/export (.xlsx)
UI   Reports > CNE Changes (Day / Week)
Email Report Emails > Report = CNE Changes (daily or weekly)
```

The refresh window is 7 days back to 7 days ahead of today
(`CHANGE_REPORT_LOOKBACK_DAYS`, `CHANGE_REPORT_LOOKAHEAD_DAYS`). Each run
updates the latest Helix values; past days keep the last status seen.

`CHANGE_REPORT_SOURCE=staging` reads change tasks already loaded by the Daily
Report pipeline (`staging.raw_changes`) instead of calling Helix. Use it when
the Helix change query cannot be used; Category 1 is then filled only if the
Product category fields are in the stored Helix payload.

## Configuration

All optional. Defaults are the standard Helix field names.

| Variable | Default |
| --- | --- |
| `CHANGE_REPORT_SOURCE` | `helix` |
| `CHANGE_REPORT_LOOKBACK_DAYS` / `CHANGE_REPORT_LOOKAHEAD_DAYS` | `7` / `7` |
| `CHANGE_REPORT_CHG_ID_FIELD` | `Infrastructure Change ID` |
| `CHANGE_REPORT_CHG_START_FIELD` / `CHANGE_REPORT_CHG_END_FIELD` | `Scheduled Start Date` / `Scheduled End Date` |
| `CHANGE_REPORT_CHG_SUMMARY_FIELD` | `Description` |
| `CHANGE_REPORT_CHG_STATUS_FIELD` | `Change Request Status` |
| `CHANGE_REPORT_PRODUCT_TIER1_FIELD` .. `TIER3_FIELD` | `Product Cat Tier 1(2)`, `Product Cat Tier 2 (2)`, `Product Cat Tier 3 (2)` |
| `CHANGE_REPORT_TASK_*_FIELD` | `RootRequestID`, `Task ID`, `Assignee Group`, `Assignee`, `Status`, `StatusReasonSelection`, `Summary` |

Confirm the Product category field names against one Helix change before go-live.

## Email

Create a subscription on **Report Emails** with **Report = CNE Changes**.
Division `All divisions (CNE)` sends one CNE-wide report. Daily subscriptions
send the selected day; weekly subscriptions send Monday–Sunday of the send
week. The body uses the Daily Report email template; the attachment is the
same workbook as the page's Excel button (All Changes plus one sheet per
department). Set the send time after the 07:10 refresh; a subscription is
skipped when no successful refresh ran that day. "Send now" is available for
Daily Report subscriptions only.

## Deployment

1. Deploy the release as usual. `start-api.sh` applies migration
   `V002__add_cne_change_report.sql` (new tables plus a `report_type` column
   on `config.report_email_subscriptions`, default `DAILY_REPORT`).
2. Add the `run-change-report.sh` line from `deploy/crontab.example`.
3. Rebuild the frontend so **Reports > CNE Changes** appears.
