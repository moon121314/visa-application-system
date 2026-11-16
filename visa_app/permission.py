"""
Tenant isolation + permission helpers for multi-tenant security.
"""

from functools import wraps

from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404


def _user_company(user):
    """Resolve the user's company from their membership, or None."""
    membership = getattr(user, "membership", None)
    return getattr(membership, "company", None) if membership else None


def log_action(user, company, action, target=None, metadata=None, request=None):
    """
    Record an AuditLog entry. Safe to call anywhere; never raises.
    Silently no-ops if the AuditLog table doesn't exist yet.
    """
    try:
        from .models import AuditLog

        ip = None
        ua = ""
        if request is not None:
            fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
            ip = fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR")
            ua = (request.META.get("HTTP_USER_AGENT") or "")[:500]

        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            company=company,
            action=action,
            target_model=target.__class__.__name__ if target else "",
            target_id=str(getattr(target, "pk", "")) if target else "",
            metadata=metadata or {},
            ip_address=ip,
            user_agent=ua,
        )
    except Exception:
        # Audit logging must never break the request
        pass


def tenant_scope_qs(queryset, user, company_field="company"):
    """
    Filter a queryset by the user's company.
    - Superuser: unfiltered (sees all, per Q4 decision)
    - Staff: filtered to their company
    - Staff without membership: raises PermissionDenied
    """
    if user.is_superuser:
        return queryset
    company = _user_company(user)
    if not company:
        raise PermissionDenied("No company membership")
    return queryset.filter(**{company_field: company})


def tenant_get_or_404(user, model, company_field="company", **lookup):
    """
    Fetch a single object with tenant isolation.
    - Superuser: any object
    - Staff: only objects from their company (else 404)
    - Staff without membership: PermissionDenied
    """
    if user.is_superuser:
        return get_object_or_404(model, **lookup)
    company = _user_company(user)
    if not company:
        raise PermissionDenied("No company membership")
    return get_object_or_404(model, **{company_field: company}, **lookup)


def require_perm(perm_codename):
    """
    Enforce a Django permission (e.g. "visa_app.change_application").
    - Superuser: always allowed
    - Otherwise: user.has_perm(perm_codename) required
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                raise PermissionDenied
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)
            if not request.user.has_perm(perm_codename):
                raise PermissionDenied(f"Missing permission: {perm_codename}")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
