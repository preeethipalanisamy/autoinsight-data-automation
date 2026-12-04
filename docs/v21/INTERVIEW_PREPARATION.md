# V21 interview preparation

## What changed in V21?

V21.1 refreshes the marketplace storefront, makes Data to Decisions the public home for the analyst workflow, and focuses admin on operating the fictional marketplace and triggering bounded data processing. The public analytics area offers live simulated activity and a one-year historical simulation; archived Olist is not selectable. The workflow view shows source-specific counts, run outcomes and reconciliation without exposing raw order records.

## Why separate public analytics from admin operations?

The portfolio should let a recruiter or reviewer understand the analytical workflow without an administrator login. Admin remains the control plane for marketplace records, manual synthetic batches and incremental pipeline runs. The public view has no write controls, customer details or quality-issue record keys.

## How does the public workflow show data lineage safely?

The API returns SQL counts for raw order snapshots, analytical facts, unmatched records, coverage and historical issue events. It returns a small latest-run summary for the selected source. It never sends fact rows or issue record keys to the browser. The lineage claim is limited to source order snapshots, not every input field.

## How are reports constrained?

Reports default to a one-year window so the historical simulation appears without a manual date adjustment. They process one source and at most 366 calendar days. KPI totals, month buckets and category totals are grouped in SQL. The CSV is created on demand; no report table or history is persisted. Eligible item order value is not represented as accounting revenue or profit.

Order fulfilment is a bounded simulation. Paid orders receive a due timestamp based on the selected seller's service profile and each product's handling profile, category and quantity. The signed QStash endpoint advances only due orders, with a maximum of 40 per request. This models seller-specific preparation and product-specific handling, not real carrier timing or address-based routing. The endpoint remains opt-in; deployment settings and the QStash schedule need to be configured and verified separately.

## How does the admin area respect Neon and Render limits?

Marketplace summary counts run in one SQL statement. The browser fetches only the selected management list instead of all lists on login and has no recurring refresh timer. The established pipeline remains manually triggered with a 100-order limit and composite cursor. The batch generator remains manually triggered and capped at 250 records.

## What is not solved by V21?

The historical Olist CSV ingestion still has a dataframe-based local acquisition/import path, and it is not suitable for repeated full refreshes on a 512 MB web service. V21 does not change that path. Live Render memory, Neon transfer and production behavior need measurements after deployment.

## What was verified?

Use the exact local test and static-check results in `TEST_VALIDATION.md`. Do not claim a live deployment, production data transfer reduction or hosted memory result without collecting it from the actual services.
