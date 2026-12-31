from django.urls import path
from . import views

urlpatterns = [
    # Config & Trust
    path("config/", views.storefront_config, name="storefront-config"),
    path("certifications/", views.certifications_public, name="certifications-public"),
    # Auth (API-01..06)
    path("auth/register/", views.auth_register, name="auth-register"),
    path("auth/verify-email/", views.auth_verify_email, name="auth-verify-email"),
    path("auth/login/", views.auth_login, name="auth-login"),
    path("auth/logout/", views.auth_logout, name="auth-logout"),
    path("auth/password/forgot/", views.auth_password_forgot, name="auth-password-forgot"),
    path("auth/password/reset/", views.auth_password_reset, name="auth-password-reset"),
    # Customer Account (API-07..10)
    path("me/", views.customer_me, name="customer-me"),
    path("me/addresses/", views.customer_addresses, name="customer-addresses"),
    path("me/addresses/<uuid:address_id>/", views.customer_address_detail, name="customer-address-detail"),
    path("me/orders/", views.customer_orders, name="customer-orders"),
    path("me/orders/<str:order_id>/", views.customer_order_detail, name="customer-order-detail"),
    path("me/wishlist/", views.customer_wishlist, name="customer-wishlist"),
    path("me/wishlist/<uuid:product_id>/", views.customer_wishlist_remove, name="customer-wishlist-remove"),
    path("me/privacy-requests/", views.customer_privacy_request, name="customer-privacy-request"),
    # Catalog & Search (API-11..13)
    path("categories/", views.categories_list, name="categories-list"),
    path("products/", views.products_list, name="products-list"),
    path("products/<slug:slug>/", views.product_detail, name="product-detail"),
    path("products/<uuid:product_id>/reviews/", views.product_reviews, name="product-reviews"),
    path("search/", views.search_products, name="search-products"),
    path("stock-alerts/", views.stock_notify_subscribe, name="stock-notify-subscribe"),
    # Cart & Coupon (API-14..16)
    path("cart/", views.cart_get, name="cart-get"),
    path("cart/items/", views.cart_items_manage, name="cart-items-manage"),
    path("cart/items/<uuid:variant_id>/", views.cart_item_delete, name="cart-item-delete"),
    path("cart/coupon/", views.cart_coupon, name="cart-coupon"),
    # Checkout & Orders (API-17..22)
    path("checkout/test-access/", views.checkout_test_access, name="checkout-test-access"),
    path("checkout/quote/", views.checkout_quote, name="checkout-quote"),
    path("checkout/orders/", views.checkout_create_order, name="checkout-orders"),
    path("checkout/orders/<str:order_number>/sandbox-pay/", views.sandbox_confirm_payment, name="sandbox-pay"),
    path("checkout/orders/<str:order_number>/verify-payment/", views.verify_razorpay_payment, name="verify-razorpay-payment"),
    path("orders/<str:number>/tracking/", views.order_tracking, name="order-tracking"),
    path("orders/<str:number>/packing-slip/", views.order_packing_slip_pdf, name="order-packing-slip"),
    path("orders/<uuid:order_id>/cancel/", views.order_cancel, name="order-cancel"),
    path("returns/", views.returns_create, name="returns-create"),
    path("uploads/", views.customer_upload_image, name="customer-upload"),
    path("uploads/private/", views.customer_private_media, name="customer-private-media"),
    # Webhooks (API-19, API-24)
    path("webhooks/payments/", views.webhook_payments, name="webhook-payments"),
    path("webhooks/shipping/", views.webhook_shipping, name="webhook-shipping"),
    # CMS & Forms
    path("content/<str:content_type>/", views.cms_content_public, name="cms-content-public"),
    path("newsletter/", views.newsletter_subscribe, name="newsletter-subscribe"),
    path("contact/", views.contact_submit, name="contact-submit"),
    path("waitlist/", views.country_waitlist_submit, name="country-waitlist"),
]
