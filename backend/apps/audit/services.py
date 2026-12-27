"""Audit logging helpers (PRD FR-ADM-10, BR-R10, UAT-41)."""
from apps.audit.models import AuditLog


def get_client_ip(request) -> str | None:
    if not request:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()[:64]
    return request.META.get("REMOTE_ADDR", "")[:64] or None


def log_audit_event(
    *,
    actor_type: str,
    actor_id=None,
    actor_label: str = "",
    action: str,
    entity: str,
    entity_id=None,
    before=None,
    after=None,
    request=None,
):
    ip = get_client_ip(request)
    ua = request.META.get("HTTP_USER_AGENT", "")[:500] if request else ""
    if not actor_label and request is not None:
        admin_user = getattr(request, "admin_user", None)
        if admin_user and actor_type == "admin":
            actor_label = f"{admin_user.email} ({admin_user.role.name})"
    return AuditLog.objects.create(
        actor_type=actor_type,
        actor_id=actor_id,
        actor_label=actor_label,
        action=action,
        entity=entity,
        entity_id=entity_id,
        before=before,
        after=after,
        ip=ip,
        user_agent=ua,
    )
