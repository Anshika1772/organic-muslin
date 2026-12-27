"""
Exact RBAC Permissions Matrix from PRD Section 13.1.
Levels:
  F = Full access
  E = Edit limited
  R = Read only
  - = None
"""
from rest_framework.permissions import BasePermission
from apps.core.exceptions import PRDAPIException

# Module keys match PRD Section 13.1
ROLE_PERMISSIONS_MATRIX = {
    "owner": {
        "products": "F",
        "inventory": "F",
        "suppliers": "F",
        "orders": "F",
        "customers": "F",
        "returns": "F",
        "refunds": "F",
        "finance": "F",
        "promotions": "F",
        "cms": "F",
        "reviews": "F",
        "settings": "F",
        "users": "F",
        "audit": "F",
        "notifications": "F",
        "reports": "F",
    },
    "operations": {
        "products": "F",
        "inventory": "F",
        "suppliers": "F",
        "orders": "F",
        "customers": "R_MASKED",
        "returns": "F",
        "refunds": "-",
        "finance": "-",
        "promotions": "F",
        "cms": "F",
        "reviews": "F",
        "settings": "E_SHIPPING",
        "users": "-",
        "audit": "R",
        "notifications": "R",
        "reports": "R_OPS",
    },
    "support": {
        "products": "R",
        "inventory": "R",
        "suppliers": "-",
        "orders": "E_NOTES",
        "customers": "E_LIMITED",
        "returns": "F",
        "refunds": "REQUEST",
        "finance": "-",
        "promotions": "-",
        "cms": "R",
        "reviews": "F",
        "settings": "-",
        "users": "-",
        "audit": "-",
        "notifications": "R",
        "reports": "-",
    },
    "finance": {
        "products": "R",
        "inventory": "R",
        "suppliers": "R",
        "orders": "R",
        "customers": "R_MASKED",
        "returns": "R",
        "refunds": "F",
        "finance": "F",
        "promotions": "R",
        "cms": "-",
        "reviews": "-",
        "settings": "E_TAX_CURRENCY",
        "users": "-",
        "audit": "R",
        "notifications": "R",
        "reports": "F",
    },
}


def get_role_permission(role_name: str, module: str, role_permissions_override: dict | None = None) -> str:
    perms = role_permissions_override or ROLE_PERMISSIONS_MATRIX.get(role_name, {})
    return perms.get(module, ROLE_PERMISSIONS_MATRIX.get(role_name, {}).get(module, "-"))


def admin_has_permission(admin_user, module: str, required: str = "R") -> bool:
    if not admin_user or admin_user.status != "active":
        return False
    level = get_role_permission(admin_user.role.name, module, admin_user.role.permissions)
    if level == "-":
        return False
    if required == "R":
        return True
    if required == "F":
        return level == "F"
    if required == "E":
        return level in ("F", "E_SHIPPING", "E_NOTES", "E_LIMITED", "E_TAX_CURRENCY", "REQUEST")
    return level == required


def require_admin_permission(request, module: str, required: str = "R", log_denied: bool = True):
    admin_user = getattr(request, "admin_user", None)
    if not admin_user:
        raise PRDAPIException(
            code="UNAUTHENTICATED",
            message="Admin login with MFA required.",
            status_code=401,
        )
    if not admin_has_permission(admin_user, module, required):
        if log_denied:
            from apps.audit.services import log_audit_event
            log_audit_event(
                actor_type="admin",
                actor_id=admin_user.id,
                action="permission_denied",
                entity=module,
                after={"required": required, "path": request.path, "method": request.method},
                request=request,
            )
        raise PRDAPIException(
            code="PERMISSION_DENIED",
            message="You do not have access.",
            status_code=403,
        )
    return admin_user


def mask_email(email: str) -> str:
    if not email or "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "***"
    else:
        masked_local = local[0] + "***" + local[-1]
    return f"{masked_local}@{domain}"


def mask_phone(phone: str) -> str:
    if not phone:
        return ""
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) <= 4:
        return "****"
    return f"+{'*' * max(4, len(digits) - 4)}{digits[-4:]}"


def mask_address(addr: dict | None) -> dict:
    if not addr:
        return {}
    return {
        "recipient_name": (addr.get("recipient_name", "")[:1] + "***") if addr.get("recipient_name") else "***",
        "phone": mask_phone(addr.get("phone", "")),
        "line1": "**** (masked)",
        "line2": "",
        "city": addr.get("city", ""),
        "region": addr.get("region", ""),
        "postal_code": addr.get("postal_code", "")[:2] + "****" if addr.get("postal_code") else "",
        "country": addr.get("country", ""),
        "masked": True,
    }


class IsAuthenticatedCustomer(BasePermission):
    def has_permission(self, request, view):
        customer = getattr(request, "customer", None)
        if not customer:
            raise PRDAPIException(
                code="UNAUTHENTICATED",
                message="Your session expired. Please sign in.",
                status_code=401,
            )
        return True


class IsVerifiedCustomer(BasePermission):
    def has_permission(self, request, view):
        customer = getattr(request, "customer", None)
        if not customer:
            raise PRDAPIException(
                code="UNAUTHENTICATED",
                message="Your session expired. Please sign in.",
                status_code=401,
            )
        if not customer.email_verified_at:
            raise PRDAPIException(
                code="EMAIL_NOT_VERIFIED",
                message="Please verify your email address before accessing account data.",
                status_code=403,
            )
        return True


class IsAuthenticatedAdmin(BasePermission):
    def has_permission(self, request, view):
        admin_user = getattr(request, "admin_user", None)
        if not admin_user:
            raise PRDAPIException(
                code="UNAUTHENTICATED",
                message="Admin authentication with MFA is required.",
                status_code=401,
            )
        return True
