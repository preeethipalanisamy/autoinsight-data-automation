# Security and Access Control Specification

## 1. Identity and access model

- Customer registration cannot set the admin role.
- Passwords are hashed with PBKDF2-HMAC-SHA256, a per-password random salt and 240,000 iterations.
- Access tokens are HMAC-SHA256 signed, expire after 12 hours and contain a positive integer user ID, boolean admin claim and integer expiry. Token parsing validates payload types, expiry and signature before database lookup.
- Current account status is read from the database on each authenticated request.
- Admin routes depend on an authenticated account with `is_admin = true`.
- Pipeline execution history is treated as operational data and requires administrator authentication.

## 2. Secret management

Configuration comes from environment variables or a local `.env` file. `.env` is ignored by Git. `.env.example` is a template; replace `APP_SECRET` and the admin password before sharing a running service or exposing it outside localhost. Never store database passwords, API tokens or Kaggle credentials in tracked files.

## 3. Input and database safety

- Pydantic validates quantities, text lengths, prices, payment methods and simulator configuration.
- Password-hash verification rejects malformed encodings and unexpected salt/digest lengths.
- Responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and a restrictive `Permissions-Policy`.
- SQLAlchemy parameterizes database interactions.
- Unique constraints protect identity, SKU, order references, event keys and idempotency.
- Conditional stock updates protect inventory under concurrent submissions.
- Protected admin routes restrict product, stock, pipeline, simulator and order-lifecycle operations.

## 4. Sensitive data practices

The seeded customers are fictional. Password hashes are stored, not raw passwords. Application logs should not record passwords or bearer tokens. Olist is anonymised historical public data; source licence terms still apply.

## 5. Local-only boundaries

The default bind address in the launcher is `127.0.0.1`. This is appropriate for a local demonstration. Do not expose the development server directly to the internet. Production use would need HTTPS termination, managed secrets, hardened token/session policy, CSRF strategy if cookies are introduced, rate limiting, audit policy, least-privilege DB accounts, backups and security review.

## 6. Known security limitations

- The default admin password in the development template is intentionally visible for first-run reproducibility and must be changed.
- The browser demo keeps bearer tokens in local storage. This is acceptable only for a controlled local demonstration; a production system should consider secure HttpOnly cookies and a broader XSS/CSRF review.
- Security response headers are a baseline hardening measure, not a substitute for a full CSP, dependency audit, penetration test or infrastructure review.
- No rate limiting, email verification, password reset or account lockout is implemented. Authentication endpoints should be placed behind an appropriately configured edge/WAF rate limit before public exposure.
- MySQL grants and network security are operator-managed and not provisioned by the application.
