from rest_framework.permissions import BasePermission


def get_user_role(user):
    """Return canonical role name for an authenticated user."""
    if not user or not user.is_authenticated:
        return "anonymous"
    if user.is_superuser:
        return "superadmin"
    if user.is_staff:
        return "admin"
    return "customer"


class IsSuperAdmin(BasePermission):
    """Allow access only to Superadmin users (is_superuser=True)."""

    message = "Only a Superadmin can perform this action."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)


class IsAdminOrSuperAdmin(BasePermission):
    """Allow access to Admin (is_staff=True) and Superadmin (is_superuser=True) users."""

    message = "Admin or Superadmin privileges are required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_staff or request.user.is_superuser)
        )
