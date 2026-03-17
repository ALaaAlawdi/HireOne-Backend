"""
Admin permission classes and decorators for secure admin operations.
"""
from functools import wraps
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, NotAuthenticated
from django.contrib.auth.models import User
from .models import AdminUser, AdminAuditLog
from apps.core.logger import setup_logger
from authapp.utils import build_response

logger = setup_logger(__name__)


class IsAdminUser(BasePermission):
    """Allows access only to admin users"""
    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and (request.user.is_staff or request.user.is_superuser)
        )


class IsActiveAdminUser(BasePermission):
    """Allows access only to active admin users with AdminUser profile"""
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        try:
            admin_profile = AdminUser.objects.get(user=request.user)
            return admin_profile.is_active
        except AdminUser.DoesNotExist:
            return False


class AdminPermissionClass(BasePermission):
    """Check specific admin permissions"""
    required_permission = None

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        try:
            admin_profile = AdminUser.objects.get(user=request.user)
            if not admin_profile.is_active:
                return False
            if self.required_permission:
                return admin_profile.has_permission(self.required_permission)
            return True
        except AdminUser.DoesNotExist:
            return False


def admin_required(permission=None):
    """
    Decorator to require admin authentication on a function-based view.

    Usage:
        @admin_required('manage_users')
        def my_admin_view(request): ...
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user or not request.user.is_authenticated:
                logger.warning("Unauthenticated admin access attempt")
                raise NotAuthenticated("Authentication required")
            try:
                admin_profile = AdminUser.objects.select_related('user').get(user=request.user)
            except AdminUser.DoesNotExist:
                logger.warning(f"Non-admin user attempted admin access: {request.user.email}")
                raise PermissionDenied("Admin access denied - user is not an admin")
            if not admin_profile.is_active:
                logger.warning(f"Inactive admin attempted access: {request.user.email}")
                raise PermissionDenied("Admin access denied - admin account is inactive")
            if permission and not admin_profile.has_permission(permission):
                logger.warning(
                    f"Admin {request.user.email} attempted unauthorized action: {permission}"
                )
                raise PermissionDenied(f"Permission denied - you don't have '{permission}' permission")
            request.admin_profile = admin_profile
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def admin_required_class_view(permission=None):
    """
    Decorator for class-based views to require admin authentication.

    Usage:
        @admin_required_class_view('manage_users')
        class MyAdminView(APIView): ...
    """
    def decorator(view_class):
        if not hasattr(view_class, 'permission_classes'):
            view_class.permission_classes = []
        if IsActiveAdminUser not in view_class.permission_classes:
            view_class.permission_classes = list(view_class.permission_classes) + [IsActiveAdminUser]

        original_dispatch = view_class.dispatch

        @wraps(original_dispatch)
        def new_dispatch(self, request, *args, **kwargs):
            try:
                if request.user and request.user.is_authenticated:
                    try:
                        admin_profile = AdminUser.objects.select_related('user').get(user=request.user)
                        request.admin_profile = admin_profile
                        if permission and not admin_profile.has_permission(permission):
                            logger.warning(
                                f"Admin {request.user.email} attempted unauthorized action: {permission}"
                            )
                            raise PermissionDenied(
                                f"Permission denied - you don't have '{permission}' permission"
                            )
                    except AdminUser.DoesNotExist:
                        logger.warning(f"Non-admin user attempted admin access: {request.user.email}")
                        raise PermissionDenied("Admin access denied - user is not an admin")
                return original_dispatch(self, request, *args, **kwargs)
            except Exception:
                raise

        view_class.dispatch = new_dispatch
        return view_class

    return decorator


def log_admin_action(
    action: str,
    resource_type: str = None,
    resource_id: int = None,
    description: str = "",
    changes: dict = None,
    status_code: str = 'success',
    error_message: str = None,
):
    """Decorator to log admin actions to the audit trail."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            try:
                response = view_func(request, *args, **kwargs)
                admin_profile = getattr(request, 'admin_profile', None)
                is_success = hasattr(response, 'status_code') and response.status_code < 400
                if admin_profile:
                    AdminAuditLog.objects.create(
                        admin_user=admin_profile,
                        action=action,
                        resource_type=resource_type,
                        resource_id=resource_id,
                        description=description,
                        changes=changes,
                        ip_address=get_client_ip(request),
                        user_agent=request.META.get('HTTP_USER_AGENT', ''),
                        status=status_code if not is_success else 'success',
                        error_message=error_message if not is_success else None,
                    )
                    logger.info(f"Admin action: {action} by {admin_profile.user.email} - {description}")
                return response
            except Exception as e:
                logger.error(f"Error in admin action '{action}': {str(e)}")
                raise
        return wrapper
    return decorator


def get_client_ip(request) -> str:
    """Get client IP address from request, considering proxies."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0]
    return request.META.get('REMOTE_ADDR')
