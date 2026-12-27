from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class PRDPagination(PageNumberPagination):
    """Lists return {items, page, page_size, total} per PRD Section 36."""
    page_query_param = "page"
    page_size_query_param = "page_size"
    page_size = 24
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response(
            {
                "items": data,
                "page": self.page.number,
                "page_size": self.get_page_size(self.request),
                "total": self.page.paginator.count,
            }
        )


def paginate_queryset_simple(queryset, request, serializer_class, default_page_size=24, max_page_size=48, context=None):
    try:
        page = max(1, int(request.query_params.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = int(request.query_params.get("page_size", default_page_size))
    except (TypeError, ValueError):
        page_size = default_page_size
    page_size = max(1, min(page_size, max_page_size))

    total = queryset.count() if hasattr(queryset, "count") else len(queryset)
    start = (page - 1) * page_size
    end = start + page_size
    slice_items = queryset[start:end]
    serializer = serializer_class(slice_items, many=True, context=context or {})
    return {
        "items": serializer.data,
        "page": page,
        "page_size": page_size,
        "total": total,
    }
