# AutoInsight — Executive Business Report

## Executive summary

AutoInsight demonstrates how a fictional multi-category marketplace can connect operational transactions with automated business reporting. It includes a browser storefront, persistent customer/order/payment/inventory records, synthetic transaction generation, an incremental ETL pipeline, source-aware analytical facts and an operations dashboard.

The main management benefit demonstrated is a traceable path from a customer checkout to a KPI refresh. This is a capability demonstration, not evidence of improved performance at a real company.

## Management questions supported

- How many orders are recorded by source and month?
- What is the eligible item order value and average order value under the documented definition?
- Which product categories account for the item value?
- What are the cancellation and simulated payment failure patterns?
- Which current product SKUs have stock at or below their reorder threshold?
- Did the latest ETL run load, update or reject records?
- Which data-quality incidents require operational attention?

## Decision-use guidance

| Observation | Management response to consider | Evidence needed |
|---|---|---|
| Repeated stock depletion | Review replenishment threshold and supplier lead times | Actual lead times, stock receipts and demand history |
| Payment failure spike in a scenario | Inspect payment service/issuer patterns in a real environment | Real gateway response codes and exposure denominators |
| Elevated cancellation rate | Segment by order stage, seller, product and reason | Cancellation reason and item/customer attributes |
| Long processing backlog | Review staffing/capacity and hand-off delays | Real timestamped process events and shift capacity |
| High ETL rejection | Pause report publication and remediate upstream contract | Failed keys, source schema and data owner confirmation |

## Current evidence limitation

No Olist CSVs were available during project creation, and no external business performance dataset has been loaded. The synthetic marketplace catalogue and transactions are generated for demonstration. No revenue growth, cost savings, conversion lift, customer satisfaction improvement or stakeholder feedback is claimed.

## Refresh and approval

Before using this report as an evidence-backed analytical deliverable, ingest the dataset, execute the investigations in `11_analytical_findings_report.md`, validate KPI denominators and replace this section with dated facts plus source references.
