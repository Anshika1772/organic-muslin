# PRD Alignment & Pending Decisions Register

Mapped to `PRD_Organic_Muslin_D2C_Full.pdf` (v1.0 Draft, 83 pages).

## Implemented Core Requirements
- **Separate Custom Applications:** Storefront (`apps/storefront`), Admin (`apps/admin`), Django REST API (`backend/`). Zero Shopify/WooCommerce; zero Django Admin replacement.
- **Database Dictionary (PRD Section 35):** All domain tables implemented with UUID PKs, integer minor units with currency codes, check constraints, unique constraints, order item snapshots, append-only `InventoryMovement` ledger, and append-only `AuditLog`.
- **Business Rules:** `BR-P01..P10` (pricing, proportional discount allocation, ROUND_HALF_UP, tax inclusive/exclusive), `BR-S01..S10` (available stock formula, row-locked reservation, bundle component deduction, low-stock alerts), `BR-O01..O09` (`OMD-YYMM-NNNNNN` numbering, strict state machine, cancel refund/release), `BR-R01..R10` (return window, defect photo check, inspection restock/damaged, refund balance cap), `BR-C02` (automated Certification Claim Gate), `BR-G01` (gift note max 250 chars, prices hidden on packing slip PDF).
- **Security & RBAC (PRD Sections 13.1, 15.2, 37, 44):** Argon2id password hashing, separate HttpOnly session cookies for storefront vs admin, mandatory admin TOTP MFA + recovery codes, backend-enforced 4-role RBAC matrix (`owner`, `operations`, `support`, `finance`), PII masking with audited reveal, HMAC-SHA256 webhook signature verification + 5-min replay protection + event idempotency, idempotent order creation (`Idempotency-Key`), password re-entry for refunds, sanitized HTML.

## Pending Business / Provider Decisions (TBD — NOT Treated as Facts)
| # | Item | Current Implementation | Owner Action Needed |
|---|---|---|---|
| 1 | Brand Name | `BRAND_NAME` (`Mridu Sut` — *Little Moments, Wrapped in Love.*) | Confirm legal entity & trademark |
| 2 | Payment Gateway | `SandboxPaymentAdapter` (interface ready) | Select Razorpay / Stripe / PayPal / Adyen |
| 3 | Shipping Carrier | `SandboxShippingAdapter` (interface ready) | Select Shiprocket / Delhivery / DHL / FedEx |
| 4 | Email & WhatsApp | `console` email + `sandbox` WhatsApp (opt-in gated) | Select SES/SendGrid/Postmark + WhatsApp BSP |
| 5 | Object Storage / CDN | `LocalObjectStorage` (S3 interface stub) | Provision S3/R2 bucket & CDN |
| 6 | Suppliers & GOTS Certs | Clearly labelled `DEMO` records | Verify real licences & TCs in GOTS database |
| 7 | Tax Rates & Legal Entity | Editable per-country in Admin Settings | Confirm GST/VAT/duties with tax advisor |
| 8 | Policy Page Copy | Marked `is_tbd=True` with draft banner | Legal review before Owner publish |
| 9 | Proposed Numeric Rules | 15d return, 15m hold, ₹1,999 free ship, threshold 5 | Approve or update in Admin Settings |
