from django.urls import path
from . import views

urlpatterns = [
    # Auth & MFA (API-30)
    path("auth/login/", views.admin_auth_login, name="admin-login"),
    path("auth/mfa/", views.admin_auth_mfa, name="admin-mfa"),
    path("auth/dev-totp/", views.admin_auth_dev_totp, name="admin-dev-totp"),
    path("auth/logout/", views.admin_auth_logout, name="admin-logout"),
    path("me/", views.admin_me, name="admin-me"),
    # Dashboard & Search
    path("dashboard/", views.admin_dashboard, name="admin-dashboard"),
    path("search/", views.admin_global_search, name="admin-search"),
    # Products & Media (API-31, API-32)
    path("products/", views.admin_products, name="admin-products"),
    path("products/<uuid:product_id>/", views.admin_product_detail, name="admin-product-detail"),
    path("media/", views.admin_media_upload, name="admin-media-upload"),
    path("categories/", views.admin_categories, name="admin-categories"),
    path("categories/<uuid:category_id>/", views.admin_category_detail, name="admin-category-detail"),
    path("collections/", views.admin_collections, name="admin-collections"),
    # Inventory (API-33)
    path("inventory/", views.admin_inventory, name="admin-inventory"),
    path("inventory/adjust/", views.admin_inventory_adjust, name="admin-inventory-adjust"),
    # Orders & Shipments (API-34, API-35)
    path("orders/", views.admin_orders, name="admin-orders"),
    path("orders/<uuid:order_id>/", views.admin_order_detail, name="admin-order-detail"),
    path("orders/<uuid:order_id>/status/", views.admin_order_status, name="admin-order-status"),
    path("orders/<uuid:order_id>/shipment/", views.admin_order_shipment, name="admin-order-shipment"),
    path("orders/<uuid:order_id>/pdf/", views.admin_order_pdf, name="admin-order-pdf"),
    # Returns & Refunds (API-36, API-37)
    path("returns/", views.admin_returns, name="admin-returns"),
    path("returns/photo/", views.admin_return_photo, name="admin-return-photo"),
    path("returns/<uuid:return_id>/", views.admin_return_detail, name="admin-return-detail"),
    path("refunds/", views.admin_refunds, name="admin-refunds"),
    # Customers (API-38)
    path("customers/", views.admin_customers, name="admin-customers"),
    path("customers/<uuid:customer_id>/reveal/", views.admin_customer_reveal, name="admin-customer-reveal"),
    # Suppliers & Certifications (API-39)
    path("suppliers/", views.admin_suppliers, name="admin-suppliers"),
    path("certifications/", views.admin_certifications, name="admin-certifications"),
    path("certifications/<uuid:cert_id>/", views.admin_certification_detail, name="admin-certification-detail"),
    # Promotions & Reviews (API-40, API-41)
    path("coupons/", views.admin_coupons, name="admin-coupons"),
    path("coupons/<uuid:coupon_id>/", views.admin_coupon_detail, name="admin-coupon-detail"),
    path("reviews/", views.admin_reviews, name="admin-reviews"),
    path("reviews/<uuid:review_id>/", views.admin_review_detail, name="admin-review-detail"),
    # CMS & Notifications (API-42)
    path("content/", views.admin_content_list, name="admin-content-list"),
    path("content/<uuid:content_id>/", views.admin_content_detail, name="admin-content-detail"),
    path("notifications/", views.admin_notifications, name="admin-notifications"),
    # Reports, Settings, Users, Audit (API-43..46)
    path("reports/<str:report_type>/", views.admin_reports, name="admin-reports"),
    path("settings/", views.admin_settings, name="admin-settings"),
    path("users/", views.admin_users, name="admin-users"),
    path("audit-logs/", views.admin_audit_logs, name="admin-audit-logs"),
]
