#!/usr/bin/env bash
# Author: Sihle Mrulwa
# Refresh the CNE Changes report. Runs separately from run-pipeline.sh, so a
# Changes failure can never affect the Daily Report pipeline or its emails.
set -euo pipefail

cd /app

# CHANGE_REPORT_SOURCE=helix (default) reads changes and tasks from Helix;
# CHANGE_REPORT_SOURCE=staging reuses change tasks already loaded by the pipeline.
python -m capabilities.change_reports.refresh --source "${CHANGE_REPORT_SOURCE:-helix}"
