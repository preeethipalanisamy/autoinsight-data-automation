# AutoInsight V19 — Analytics and Business Interpretation Guide

## Intended audience
Business owners, operations managers, merchandising teams and analysts who need a reliable explanation of performance without needing to understand SQL or pipeline internals.

## Reading the dashboard
1. Confirm the selected data source and currency.
2. Read the eligible item order value and eligible order count together.
3. Review average order value only with its eligible-order denominator.
4. Inspect the trend and category mix for concentration or changes.
5. Check cancellations, payment failures and data-quality issues before drawing operational conclusions.
6. Review inventory quantities against reorder levels.
7. Use the analyst briefing as a starting point for discussion, not as an automatic instruction.

## What the current data can answer
- What eligible item order value and order count are recorded?
- What is the average eligible order value?
- Which categories contribute the largest eligible item order value?
- How many orders are cancelled or payment-failed?
- Which SKUs are at or below configured reorder thresholds?
- How many pipeline/quality events have been recorded?

## What the current data cannot answer reliably
- Website conversion rate or funnel drop-off: no visitor/session event model is available.
- Profit, gross margin or contribution: product cost, shipping cost, discounts and operating expense data are incomplete or absent.
- Customer lifetime value/churn prediction: current customer/order history is not a validated longitudinal cohort model.
- Forecasted demand or optimal reorder quantity: no validated forecast model or lead-time/demand uncertainty model is implemented.

## Communication template
**What happened:** state the measured KPI and selected source/period.  
**Why it matters:** explain the operational consequence without claiming causality.  
**What to check next:** identify a practical investigation and the data needed.  
**What we cannot conclude:** state missing data or methodology limitations.
