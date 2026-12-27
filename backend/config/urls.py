"""Versioned URL routing for Organic Muslin D2C Platform."""
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def health_check(request):
    return Response(
        {
            "status": "ok",
            "service": "organic-muslin-d2c-api",
            "version": "1.0.0",
            "brand": settings.BRAND_NAME,
            "payment_provider": settings.PAYMENT_PROVIDER,
            "shipping_provider": settings.SHIPPING_PROVIDER,
        }
    )


urlpatterns = [
    path("api/health/", health_check, name="health-check"),
    # OpenAPI / Swagger documentation (PRD Section 8)
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    # Versioned Customer & Public API
    path("api/v1/", include("api.v1.urls")),
    # Separate Custom Admin API
    path("api/v1/admin/", include("api.admin_v1.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
