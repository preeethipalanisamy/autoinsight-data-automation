# Database Migration and Recovery Runbook

## 1. Purpose and supported paths

AutoInsight uses SQLAlchemy models and Alembic revisions under `migrations/`. The application startup applies pending revisions through `upgrade_database()`. SQLite is the verified local development database. PostgreSQL schema DDL is compile-checked, but a live Neon/PostgreSQL migration has not yet been executed in this environment.

## 2. Migration safety behaviour

The migration runner supports three starting states:

| Database state | Behaviour |
|---|---|
| Empty database | Applies Alembic revisions from base to head |
| Legacy unversioned database whose tables and structure match current SQLAlchemy metadata | Stamps the initial revision, preserving existing records, then upgrades to head |
| Partial, unexpected, or structurally mismatched unversioned database | Stops with an explicit error; it does not guess or stamp |

Schema adoption compares the live database structure with SQLAlchemy metadata before stamping. A partial schema is not automatically repaired because that could conceal missing tables or incompatible columns.

Migrations use the same SQLAlchemy connection as the application engine. This avoids accidentally running the revision against the static SQLite URL in `alembic.ini` when the configured database is PostgreSQL.

## 3. Before a migration

1. Identify the target environment and confirm the `DATABASE_URL` points to the intended database.
2. Take a provider-native backup or export. For Neon, use the provider's backup/restore capabilities or `pg_dump` from a secured operator workstation.
3. Record the current revision with `python -m alembic current`.
4. Review available revisions with `python -m alembic history`.
5. Review the migration source and its downgrade path.
6. Test the migration against a disposable database with the same database engine and a representative schema/data sample.
7. Schedule the change when application traffic is low; schema changes may lock tables depending on the engine and operation.

Never place database URLs, passwords, exported production data, or backup files in Git or this project ZIP.

## 4. Apply and verify

From the project root:

```bash
python -m alembic current
python -m alembic upgrade head
python -m alembic current
```

The default application startup also applies pending revisions. For hosted deployments, inspect the Render startup logs and then verify `/ready` and core read/write workflows.

After migration, verify:
- Alembic reports the expected head revision.
- Required tables, columns, indexes and constraints exist.
- Existing customer/order/fact row counts remain plausible.
- Login, checkout, inventory update and ETL smoke workflows succeed.
- Analytics source separation and KPI totals remain consistent.

## 5. Recovery and rollback

Application-code rollback and database rollback are separate operations. Reverting a Render deployment does not reverse a database migration.

For a failed migration:
1. Stop repeated deploy attempts until the database state is understood.
2. Preserve logs and record `alembic_version`.
3. Determine whether the migration committed fully, partially, or not at all.
4. Restore the pre-migration backup into a separate recovery database first.
5. Validate the restored database before redirecting the application.
6. If the migration is safely reversible, use a reviewed Alembic downgrade plan. Do not run `downgrade -1` blindly against production.
7. Prefer a forward corrective migration when data transformations or destructive operations make downgrade unsafe.

Do not delete `alembic_version`, drop tables, or manually stamp a revision to bypass an error without a reviewed recovery plan.

## 6. Verification coverage in this release

Automated tests cover:
- Fresh empty SQLite database migration to the current revision.
- Adoption of a matching legacy `create_all()` schema without losing a pre-existing row.
- Rejection of an unversioned partial schema.
- Rejection of a schema that differs from model metadata.
- Repeated upgrades without duplicate revision rows or data loss.
- Production deployment preflight rejection of SQLite and weak/missing secrets.

Not yet verified:
- Live PostgreSQL/Neon migration and rollback.
- Live MySQL 8 migration.
- Provider backup restoration.
- High-volume migration lock duration and concurrent application traffic.
