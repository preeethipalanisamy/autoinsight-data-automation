# Automated Business Reporting

## 1. Purpose and operating model

AutoInsight now generates repeatable, source-separated business performance reports for a selected date range. Reports include KPI definitions, monthly trends, top categories, data-quality issue event counts, pipeline run status counts and deterministic business observations.

The report builder is shared by the administrator API and a command-line generator. It does not invent missing values or combine the two source currencies.

## 2. Source and value rules

| Source | Classification | Currency |
|---|---|---|
| `AUTOINSIGHT_SYNTHETIC` | Synthetic marketplace simulation | INR |
| `OLIST_HISTORICAL` | Historical public dataset | BRL |

The report uses analytical order facts for exactly one source. Eligible item order value excludes `cancelled`, `canceled` and `payment_failed` orders. It is not accounting revenue, net sales or profit.

The reporting date range is inclusive. The API and script default to the most recent 30 calendar days when explicit dates are not supplied.

## 3. Administrator API

- `GET /api/admin/reports/business`
- `GET /api/admin/reports/business.csv`

Query parameters:
- `source_id`: `AUTOINSIGHT_SYNTHETIC` or `OLIST_HISTORICAL`
- `start_date`: optional ISO date (`YYYY-MM-DD`)
- `end_date`: optional ISO date (`YYYY-MM-DD`)

Both routes require administrator authentication. Unknown sources and reversed date ranges return HTTP 422. The JSON route returns report metadata, KPI definitions, KPIs, monthly trends, top categories, business observations and limitations. The CSV route exports KPI, monthly trend, pipeline status and category rows. Text fields are neutralized when they begin with spreadsheet formula characters to reduce CSV formula-injection risk.

## 4. Command-line generation

From the project root with the configured Python environment and database available:

```bash
python scripts/generate_business_report.py --source-id AUTOINSIGHT_SYNTHETIC --days 30
python scripts/generate_business_report.py --source-id OLIST_HISTORICAL --start-date 2017-01-01 --end-date 2017-03-31
```

Default output directory:

`data/exports/business_reports/`

Each invocation creates one JSON report and one CSV report. The filenames contain source ID and period boundaries. Generated exports are runtime outputs and are not committed as static findings.

## 5. Host-level scheduling

The script is intentionally compatible with a host scheduler. It does not create an in-process reporting scheduler, persistent report history, or external notification delivery.

Example Linux cron entry for a daily synthetic-source 30-day rolling report (adjust the absolute paths and virtual-environment path for the host):

```cron
0 7 * * * cd /opt/autoinsight && /opt/autoinsight/.venv/bin/python scripts/generate_business_report.py --source-id AUTOINSIGHT_SYNTHETIC --days 30 >> logs/business-report.log 2>&1
```

For Windows, create a Task Scheduler action that runs the project's Python executable with `scripts/generate_business_report.py` and the required arguments. Ensure the task uses the intended working directory and database environment variables.

A scheduled run writes files only. Email, Slack, SMS and webhook delivery are not configured.

## 6. Dashboard workflow

1. Sign in as an administrator.
2. Select the source in the analytics source selector.
3. Choose report start and end dates.
4. Select **Generate report** to render the KPI and observation preview.
5. Select **Download CSV** to export the same source and date window.

Changing source or date range requires generating a fresh report before downloading. Dashboard controls use the authenticated administrator API.

## 7. Interpretation and limitations

- `unique_customers` counts distinct non-null customer keys among all orders in the period, including cancelled orders.
- `quality_issue_events` counts recorded issue events for the source and period, not unique affected records.
- Pipeline run counts are system-wide because pipeline runs are not currently source-scoped in the schema.
- Category allocation uses the stored order-level category breakdown. It is not a product-level margin calculation.
- Business observations are transparent deterministic rules (for example, high cancellation rate or category concentration), not causal explanations, forecasts or AI-generated recommendations.
- A report with no facts is valid and reports zero metrics with a no-data observation.
- The CLI requires database connectivity and schema initialization. Hosted database scheduling must be configured by the deployment operator; this project does not provision a cron service automatically.

## 8. Verification

Automated tests cover source isolation, inclusive date filtering, eligible-value status rules, customer counts, quality issue counts, pipeline status counts, source/currency metadata, CSV output, date validation and administrator authorization.

External cron/Task Scheduler execution, production database operation and browser visual testing remain environment-level checks.
