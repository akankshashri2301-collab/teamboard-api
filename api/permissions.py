from rest_framework.permissions import BasePermission

from .models import Company


class IsAdminUser(BasePermission):
    """Allows only companies whose role is ADMIN (not is_staff / is_superuser)."""

    message = 'Only platform admins can access this resource.'

    def has_permission(self, request, view):
        # AnonymousUser has no company, so check authentication first.
        # DRF then answers 401 when there is no token and 403 for a CLIENT.
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.company.role == Company.Role.ADMIN
        )
