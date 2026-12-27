# API Reference — Organic Muslin D2C Platform

Interactive OpenAPI / Swagger UI is served live at:
- Schema JSON/YAML: `GET /api/schema/`
- Swagger UI: `GET /api/docs/`

## Conventions (PRD Section 17 & 36)
- Base URLs:
  - Customer & Public: `/api/v1/`
  - Custom Admin: `/api/v1/admin/`
- Every response includes `X-Request-Id`.
- All monetary amounts are **integer minor units** (paise, cents) paired with an ISO 4217 currency code.
- Unified error format:
  ```json
  { "error": { "code": "STOCK_UNAVAILABLE", "message": "...", "fields": {} } }
  ```
- Separate sessions:
  - Storefront: `omd_customer_session` HttpOnly cookie (or `X-Customer-Token` dev header)
  - Admin: `omd_admin_session` HttpOnly cookie (or `X-Admin-Token` dev header) — MFA required + 30 min idle / 12 h absolute expiry.

## Key Customer Endpoints (`/api/v1/`)
- `GET /config/`, `GET /certifications/`
- `POST /auth/register/`, `POST /auth/verify-email/`, `POST /auth/login/`, `POST /auth/logout/`, `POST /auth/password/forgot/`, `POST /auth/password/reset/`
- `GET/PATCH /me/`, `GET/POST /me/addresses/`, `PATCH/DELETE /me/addresses/{id}/`, `GET /me/orders/`, `GET /me/orders/{id}/`, `GET/POST /me/wishlist/`, `DELETE /me/wishlist/{product_id}/`, `POST /me/privacy-requests/`
- `GET /categories/`, `GET /products/`, `GET /products/{slug}/`, `GET /search/?q=`, `GET/POST /products/{product_id}/reviews/`, `POST /stock-alerts/`
- `GET /cart/`, `POST/PATCH /cart/items/`, `DELETE /cart/items/{variant_id}/`, `POST/DELETE /cart/coupon/`
- `POST /checkout/quote/`, `POST /checkout/orders/` (requires `Idempotency-Key`), `POST /checkout/orders/{number}/sandbox-pay/`
- `GET /orders/{number}/tracking/?email=`, `GET /orders/{number}/packing-slip/`, `POST /orders/{id}/cancel/`, `POST /returns/`
- `POST /webhooks/payments/`, `POST /webhooks/shipping/` (HMAC-SHA256 + 5-min timestamp replay check)
- `GET /content/{type}/`, `POST /newsletter/`, `POST /contact/`, `POST /waitlist/`

## Key Admin Endpoints (`/api/v1/admin/`)
- `POST /auth/login/`, `POST /auth/mfa/`, `POST /auth/logout/`, `GET /me/`
- `GET /dashboard/?range=today|7d|30d|month`, `GET /search/?q=`
- `GET/POST /products/`, `GET/PATCH/DELETE /products/{id}/`, `POST /media/`
- `GET/POST /categories/`, `PATCH /categories/{id}/`, `GET/POST /collections/`
- `GET /inventory/`, `POST /inventory/adjust/`
- `GET /orders/`, `GET/PATCH /orders/{id}/`, `PATCH /orders/{id}/status/`, `POST /orders/{id}/shipment/`, `GET /orders/{id}/pdf/?type=packing-slip`
- `GET /returns/`, `PATCH /returns/{id}/`, `GET/POST /refunds/` (Owner/Finance + password re-entry)
- `GET /customers/`, `POST /customers/{id}/reveal/` (audited PII reveal)
- `GET/POST /suppliers/`, `GET/POST /certifications/`, `PATCH /certifications/{id}/`
- `GET/POST /coupons/`, `PATCH /coupons/{id}/`
- `GET /reviews/`, `PATCH /reviews/{id}/`
- `GET /content/`, `PATCH /content/{id}/` (Owner approval enforced on policy pages)
- `GET /notifications/`, `GET /reports/{sales|inventory|returns|refunds|countries}/?format=json|csv`
- `GET/PATCH /settings/`, `GET/POST /users/`, `GET /audit-logs/`
