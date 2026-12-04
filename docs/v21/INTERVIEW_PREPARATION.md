# V21 interview preparation

## What changed in V21?

V21 adds a guided Data Intelligence Studio to the existing administrator experience. It brings together operational SQL profiling, incremental preparation, quality and lineage review, and source-specific reporting. The studio orchestrates current capabilities instead of duplicating storage or creating a separate ETL path.

## Why keep the workflow manual?

Render Free services can sleep and the database has a constrained network-transfer allowance. A user-triggered bounded batch is predictable and visible. V21 adds no always-on worker or polling loop.

## How does the incremental pipeline avoid a full historical reread?

The synthetic order pipeline uses a composite `(updated_at, id)` watermark, retrieves at most 100 orders in one invocation, and reconciles missing raw snapshots or analytical facts. Later runs resume from the cursor while repairing missing governed-layer rows.

## How does the Studio keep database traffic bounded?

It reuses one combined admin-dashboard response containing SQL aggregate analytics, operational profiling, pipeline history, quality summary and lineage. The browser does not fetch or cache analytical fact rows. Existing grouped SQL and result limits stay in place.

## What is the boundary of the profile and quality claims?

The profile checks the current operational marketplace tables using counts and existence checks. Quality history reports recorded issue events. Neither represents a complete audit of every source field, and historical issue events do not automatically mean a defect is still active.

## Why is the Olist ingestion path called out?

It is legacy and separate from the incremental synthetic path. It currently reads multiple CSVs into pandas dataframes and preloads target keys, which can raise memory use and database traffic for a full refresh. V21 does not run it or claim it is appropriate for repeated execution on a 512 MB service.

## What was verified?

Use the exact local test and static-check results in `TEST_VALIDATION.md` for the release branch. Do not describe Neon transfer, Render RSS, production deployment, or hosted browser behavior as verified without running those checks against the actual services.
