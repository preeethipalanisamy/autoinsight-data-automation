# System Design Document

## 1. Application structure

```text
app/
  main.py                 FastAPI routes and app lifecycle
  models.py               SQLAlchemy schema (15 tables)
  schemas.py              Pydantic request models
  core/config.py          environment configuration
  core/database.py        engine/session setup
  core/security.py        PBKDF2 password hashing and signed tokens
  services/seed.py        deterministic categories/products/demo accounts
  services/marketplace.py order, inventory and lifecycle rules
  services/pipeline.py    incremental ETL and Olist CSV ingestion
  services/analytics.py   source-specific KPI calculations
  services/runtime.py     simulator and process scheduler
  static/                 storefront, dashboard, CSS and browser JavaScript
```

## 2. Order state model

```mermaid
stateDiagram-v2
  [*] --> created
  created --> paid: simulated payment succeeds
  created --> payment_failed: simulated payment fails
  paid --> processing: lifecycle event
  paid --> cancelled: customer cancellation
  processing --> shipped: dispatch event
  processing --> cancelled: customer cancellation before dispatch
  shipped --> delivered: delivery event
  delivered --> [*]
  cancelled --> [*]
  payment_failed --> [*]
```

A successful checkout decrements stock with a conditional database update (`quantity_available >= requested_quantity`). If the conditional update affects no row, the transaction is rolled back. A failed payment creates an auditable failed payment/order but does not reserve inventory. Cancellation restores stock only for `paid` and `processing` orders. `shipped` and `delivered` orders cannot be cancelled through the customer endpoint.

## 3. API surface

| Area | Route | Access |
|---|---|---|
| Health | `GET /health` | Public |
| Storefront | `GET /api/categories`, `GET /api/products`, `GET /api/products/{id}` | Public |
| Identity | `POST /api/auth/register`, `/login`, `GET /api/auth/me` | Public / authenticated |
| Orders | `POST /api/orders`, `GET /api/orders/me`, `GET /api/orders/{id}/tracking`, `POST /api/orders/{id}/cancel` | Customer token |
| Analytics | `GET /api/analytics/overview`, `/trends`, `/categories` | Public aggregate data |
| Pipeline | `GET /api/pipeline/runs`, `POST /api/admin/pipeline/run` | Public history / admin run |
| Olist | `POST /api/admin/olist/ingest` | Admin |
| Simulator | `/api/admin/simulator/start`, `/stop`, `/batch`, `/scenario` | Admin |
| Operations | `GET /api/admin/operations`, `/customers`, `/sellers`, `/orders`, `/products`, `/payments` | Admin |
| Product/seller administration | `POST/PATCH /api/admin/products`, `PATCH /api/admin/products/{id}`, `POST/PATCH /api/admin/sellers` | Admin |
| Customer/inventory administration | `PATCH /api/admin/customers/{id}/status`, `PATCH /api/admin/inventory/{product_id}` | Admin |
| Order operations | `POST /api/admin/orders/{id}/advance` | Admin |

FastAPI's interactive OpenAPI page is available at `/docs` after start.

## 4. Authentication

Customer and admin accounts share the customer entity. An admin flag enables privileged operations. Passwords are never stored in plain text. The application issues a compact HMAC-signed access token with customer ID, admin claim and expiry. The API reloads the customer record before accepting the token, so deactivated accounts are denied.

## 5. Data model

Operational entities are normalized around customer, seller, category, product, inventory, order, order item and payment. Status/fulfilment history is append-oriented. Analytics facts are separated by `source_id`; the composite unique business key is `(source_id, source_order_id)`.

## 6. API and failure behaviour

- Invalid request payloads are rejected by Pydantic.
- Unknown products produce 404; unavailable stock produces 409.
- Duplicate idempotency keys for the same customer return the earlier order; attempting to replay another customer's key returns 409.
- Non-admin calls to protected routes return 403.
- Invalid lifecycle transitions return 409.
- Missing Olist files return an actionable API error naming the required files.
- ETL runs record failure status and message, then re-raise for operator visibility.

## 7. Background execution

The application starts a process-local pipeline scheduler on normal app startup. It waits the configured interval before its first scheduled run. The simulator is started explicitly by an administrator. The scheduler is not durable across host shutdown and must not be described as always-on.
