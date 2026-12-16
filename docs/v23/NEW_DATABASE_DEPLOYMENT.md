# V23 New Neon Database Deployment

This release is intended for a separate, empty Neon database. Do not reuse the existing production database URL if you want its order history left untouched.

## 1. Create the database

Create a new Neon project and database for V23. Copy its pooled PostgreSQL connection string from Neon. Keep the connection string private.

## 2. Deploy the project

Upload the contents of this ZIP to a new GitHub branch or repository. In Render, create or update the web service from that code and set `DATABASE_URL` to the new Neon connection string. Keep the existing one-worker start command and manual deployment setting. Set a unique `APP_SECRET` and a new admin password.

On first startup, Render runs Alembic migrations and initializes the product catalogue, sellers, inventory, and synthetic customer identities. Because this database is new, the V23 order tables begin empty. Do not run the clean-reset utility against the existing Neon project.

## 3. Verify before enabling scheduled orders

Check Render build/runtime logs and open `/ready`. Confirm the app reports the V23 version, products appear, `/dashboard` loads, and Admin inventory shows opening stock. Keep `CONTINUOUS_ORDERS_ENABLED=false` during this check.

## 4. Connect QStash

Set the QStash current and next signing keys in Render. Set `ORDER_LIFECYCLE_ENABLED=true`, `ORDER_LIFECYCLE_MIN_ORDER_ID=0`, `ORDER_LIFECYCLE_DESTINATION_URL=https://YOUR-RENDER-SERVICE.onrender.com/api/scheduler/order-lifecycle`, and `CONTINUOUS_ORDERS_ENABLED=true`. Keep `CONTINUOUS_ORDER_INTERVAL_MINUTES=30`.

From a local PowerShell window opened in the project folder, set the sync script's local values (these do not get copied from Render automatically):

```powershell
$secureToken = Read-Host "QStash API token" -AsSecureString
$env:QSTASH_TOKEN = [System.Net.NetworkCredential]::new("", $secureToken).Password
$env:AUTOINSIGHT_PUBLIC_URL = "https://YOUR-RENDER-SERVICE.onrender.com"
$env:ORDER_LIFECYCLE_DESTINATION_URL = "$($env:AUTOINSIGHT_PUBLIC_URL)/api/scheduler/order-lifecycle"
$env:ORDER_LIFECYCLE_ENABLED = "true"
$env:ORDER_LIFECYCLE_MIN_ORDER_ID = "0"
$env:CONTINUOUS_ORDERS_ENABLED = "true"
$env:CONTINUOUS_ORDER_INTERVAL_MINUTES = "30"
$env:SCHEDULER_TIMEZONE = "Asia/Kolkata"
python scripts/sync_qstash_schedule.py
Remove-Item Env:QSTASH_TOKEN
```

The script installs a single half-hour schedule, configures at most one retry, and removes the prior hourly schedule ID. Check the QStash schedule list and logs for a successful callback before relying on it.

## 5. Monitor actual usage

For the first several days, check Neon public network transfer and compute, Render memory and request logs, and QStash daily message usage. The expected schedule is 48 deliveries per day before retries. If resource use rises faster than expected, set `CONTINUOUS_ORDERS_ENABLED=false` in Render and redeploy while investigating. Do not increase frequency until measured transfer leaves comfortable monthly headroom.

The package cannot confirm cloud resource usage before it is deployed against your new Neon and QStash projects.
