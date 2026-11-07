-- CNE Changes report (additive; the Daily Report tables are unchanged).
--
-- reporting.change_report_records holds one row per change task in the
-- refresh window (by default 7 days back to 7 days ahead of the change's
-- scheduled start). Each refresh upserts the latest Helix values, so past
-- days keep the last status that was seen for them.

CREATE TABLE IF NOT EXISTS reporting.change_report_records (
    request_id        TEXT NOT NULL,              -- # Change Number (CRQ...)
    task_id           TEXT NOT NULL DEFAULT '',   -- TMS task (TAS...)
    division          TEXT NOT NULL,              -- Division (from config.division_groups)
    assignee_group    TEXT NOT NULL,              -- Department (task assignee group)
    assignee          TEXT,                       -- Implementer (task assignee)
    scheduled_start   TIMESTAMP,                  -- Date, workspace-local
    scheduled_end     TIMESTAMP,
    time_window       TEXT NOT NULL CHECK (time_window IN ('Day', 'Night')),
    system_ci         TEXT NOT NULL DEFAULT 'Change',  -- System(CI's)
    product_category  TEXT,                       -- Category 1 (Product category tiers)
    summary           TEXT,                       -- Change Description
    status            TEXT,                       -- Helix task status, as recorded
    status_reason     TEXT,
    change_status     TEXT,                       -- Helix change request status
    source            TEXT NOT NULL DEFAULT 'helix_api',
    first_seen_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    refreshed_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (request_id, task_id)
);

CREATE INDEX IF NOT EXISTS idx_change_report_scheduled_start
    ON reporting.change_report_records(scheduled_start);
CREATE INDEX IF NOT EXISTS idx_change_report_scope
    ON reporting.change_report_records(division, assignee_group);

-- One row per refresh, for freshness checks and the Pipeline Status screen.
CREATE TABLE IF NOT EXISTS reporting.change_report_refreshes (
    id            BIGSERIAL PRIMARY KEY,
    started_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at   TIMESTAMPTZ,
    status        TEXT NOT NULL DEFAULT 'RUNNING'
                  CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    source        TEXT NOT NULL,
    window_start  DATE,
    window_end    DATE,
    rows_loaded   INT NOT NULL DEFAULT 0,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_change_report_refreshes_recent
    ON reporting.change_report_refreshes(started_at DESC);

-- Report Emails can now send either report. Existing subscriptions keep
-- DAILY_REPORT and behave exactly as before.
ALTER TABLE config.report_email_subscriptions
    ADD COLUMN IF NOT EXISTS report_type TEXT NOT NULL DEFAULT 'DAILY_REPORT';
ALTER TABLE config.report_email_subscriptions
    DROP CONSTRAINT IF EXISTS report_email_subscriptions_report_type_check;
ALTER TABLE config.report_email_subscriptions
    ADD CONSTRAINT report_email_subscriptions_report_type_check
    CHECK (report_type IN ('DAILY_REPORT', 'CNE_CHANGES'));
