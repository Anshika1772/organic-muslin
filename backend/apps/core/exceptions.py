"""
Unified PRD error format (Sections 17 and 36.1):
{"error": {"code": "STOCK_UNAVAILABLE", "message": "...", "fields": {...}}}
"""
import logging
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class PRDAPIException(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "VALIDATION_ERROR"
    default_detail = "One or more fields are invalid."

    def __init__(self, code=None, message=None, status_code=None, fields=None, details=None):
        self.error_code = code or self.default_code
        self.error_message = message or str(self.default_detail)
        if status_code is not None:
            self.status_code = status_code
        self.fields = fields or {}
        self.details = details
        super().__init__(detail=self.error_message, code=self.error_code)


def _flatten_errors(detail):
    fields = {}
    if isinstance(detail, dict):
        for k, v in detail.items():
            if isinstance(v, list):
                fields[k] = str(v[0]) if len(v) == 1 else [str(x) for x in v]
            else:
                fields[k] = str(v)
    elif isinstance(detail, list) and detail:
        fields["non_field_errors"] = str(detail[0])
    return fields


def prd_exception_handler(exc, context):
    request = context.get("request")
    request_id = getattr(request, "request_id", "unknown") if request else "unknown"

    if isinstance(exc, PRDAPIException):
        payload = {
            "error": {
                "code": exc.error_code,
                "message": exc.error_message,
                "fields": exc.fields,
            }
        }
        if exc.details is not None:
            payload["error"]["details"] = exc.details
        return Response(payload, status=exc.status_code)

    response = exception_handler(exc, context)
    if response is not None:
        code = "VALIDATION_ERROR"
        message = "One or more fields are invalid."
        fields = {}

        if isinstance(exc, ValidationError):
            fields = _flatten_errors(response.data)
            message = next(iter(fields.values()), message)
            if isinstance(message, list):
                message = message[0]
        elif response.status_code == 401:
            code = "UNAUTHENTICATED"
            message = "Authentication required or session expired."
        elif response.status_code == 403:
            code = "PERMISSION_DENIED"
            message = "You do not have access."
        elif response.status_code == 404:
            code = "NOT_FOUND"
            message = "Resource not found."
        elif response.status_code == 405:
            code = "METHOD_NOT_ALLOWED"
            message = "Method not allowed."
        elif response.status_code == 429:
            code = "RATE_LIMITED"
            message = "Too many requests. Please try again later."
        else:
            message = str(response.data.get("detail", message)) if isinstance(response.data, dict) else str(response.data)

        response.data = {
            "error": {
                "code": code,
                "message": str(message),
                "fields": fields,
            }
        }
        return response

    # Unhandled server exception — never expose stack traces or secrets (PRD 42, 44)
    logger.exception("Unhandled API exception [request_id=%s]", request_id)
    return Response(
        {
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"Something went wrong on our side. Please try again. Reference: {request_id}.",
                "fields": {},
                "request_id": request_id,
            }
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
