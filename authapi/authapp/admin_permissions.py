# Moved to apps/adminpanel/permissions.py — kept here for backward-compatible imports.
from apps.adminpanel.permissions import (
    IsAdminUser,
    IsActiveAdminUser,
    AdminPermissionClass,
    admin_required,
    admin_required_class_view,
    log_admin_action,
    get_client_ip,
)

__all__ = [
    "IsAdminUser",
    "IsActiveAdminUser",
    "AdminPermissionClass",
    "admin_required",
    "admin_required_class_view",
    "log_admin_action",
    "get_client_ip",
]
