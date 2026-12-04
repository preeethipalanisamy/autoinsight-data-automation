# AutoInsight V22 Interview Preparation

## Explain the project

AutoInsight is a fictional marketplace and analytics workflow. Customers can register and place simulated orders; an administrator can generate a bounded batch from synthetic customer identities. Both paths feed one synthetic source, then an incremental pipeline maps operational orders into raw snapshots and analytics facts. A public read-only dashboard summarizes the source, pipeline, quality events and business results.

## Why keep one source?

The historical source was not populated in the deployed database and made the analytics page appear empty. V22 removes it from the active dashboard and reports so the marketplace activity has one clear path from order to decision. Legacy acquisition/archive code is inactive and is not part of the active source.

## How does the clean reset work?

It preserves catalog and account reference data while clearing orders and dependent records, synthetic facts and snapshots, quality and pipeline history, and the pipeline watermark. It restores category-based opening stock. Reset is a preview-first command, not an application-startup side effect, and applying requires explicit flags after a backup.

## How do you keep the system bounded?

The Admin batch is capped at 100 orders, the ETL page is capped at 100 orders, and due lifecycle processing is capped at 40 orders. The Render deployment uses one web worker. Analytics values are grouped in SQL, and public analytics have no polling loop. QStash sends one hourly sweep rather than messages for every order transition.

## What do the quality cases mean?

The optional quality events are labeled training scenarios and are stored as warning events without changing operational orders or payments. They help explain quality-event reporting but should not be presented as defects discovered in real customer data.

## What does QStash do?

It calls a signature-protected hourly endpoint. The endpoint queries due orders and advances those whose seller/product/category timing has elapsed. Each paid order gets a realistic simulated delay before its next stage. The app does not use QStash to create batches. The feature remains off until the operator sets the activation boundary and signing variables.

## What are the limitations?

All marketplace activity, payment outcomes, quality cases, and fulfillment stages are simulated. The dashboard describes recorded order facts, not accounting revenue, profit, conversion, forecasts, or real carrier tracking. Free-tier quotas are monitored operational targets; public usage can still vary, so live usage must be checked in provider consoles.
