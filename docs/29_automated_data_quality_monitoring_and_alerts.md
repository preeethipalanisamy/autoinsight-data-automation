# Automated Data Quality Monitoring and Alerts

## Purpose and execution model

V13 evaluates operational monitoring rules when the administrator operations endpoint is requested. The dashboard refreshes this endpoint on initial load, manual refresh and its existing 30-second refresh cycle. The evaluator is read-only: it does not modify pipeline records or quality issues. Alerts are derived from stored history and are not persisted as separate alert records.

## Active rules

| Rule | Default trigger | Severity | Evaluation window |
|---|---:|---|---|
| Repeated pipeline failures | At least 2 failed runs | Critical | Previous 24 hours |
| High rejection rate | At least 5% rejected in a run with records read | Warning | Each run started in previous 24 hours |
| Repeated quality rule | At least 10 events for one source/rule | Warning | Previous 24 hours |
| Stale successful refresh | Last successful refresh is at least 24 hours old | Warning | Latest successful run |

Thresholds are configurable with environment variables: `ALERT_FAILED_RUNS_THRESHOLD`, `ALERT_REJECTION_RATE_PCT`, `ALERT_REPEATED_RULE_THRESHOLD`, and `ALERT_STALE_SUCCESS_HOURS`. Defaults are 2, 5, 10 and 24 respectively. Configure these in the deployment environment; do not commit secrets or environment-specific values.

A run with zero records read does not produce a rejection-rate alert because the denominator is undefined. Old failures and quality issues outside the 24-hour window are excluded from burst alerts. Stale-refresh alerts are only evaluated after at least one successful run with a finish timestamp exists; a never-run pipeline is shown as no successful refresh in the existing dashboard KPI.

## Alert payload and access

The `monitoring` object is included in `GET /api/admin/operations`, protected by the existing administrator authorization dependency. It contains generation time, window, alert count, alert details, configured thresholds and a delivery disclosure. Dynamic alert labels and messages are escaped by the dashboard renderer.

## Important delivery limitation

V13 is dashboard-based rule evaluation, not an external notification service. It does not send email, SMS, Slack, webhooks or push notifications. It does not run independently when nobody opens the dashboard. The 30-second refresh is browser polling while an authenticated administrator dashboard is open. A future hosted worker plus a notification provider and persisted alert lifecycle would be required for unattended delivery, acknowledgements and escalation.

## Verification

Tests cover repeated failures, rejection rates, recurring quality rules, old-event exclusion, zero-read handling, stale successful refresh detection, administrator-only API access and safe dashboard rendering. These are local automated tests; external delivery and deployed scheduling are not claimed.
