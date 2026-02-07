"""
Admin permission classes and decorators for secure admin operations
"""
from functools import wraps
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, NotAuthenticated
from django.contrib.auth.models import User
from .models import AdminUser, AdminRole, AdminAuditLog
from .logger import setup_logger
from .utils import build_response

logger = setup_logger(__name__)


class IsAdminUser(BasePermission):
    """
    Allows access only to admin users
    """
    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and (request.user.is_staff or request.user.is_superuser)
        )


class IsActiveAdminUser(BasePermission):
    """
    Allows access only to active admin users with AdminUser profile
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        try:
            admin_profile = AdminUser.objects.get(user=request.user)
            return admin_profile.is_active
        except AdminUser.DoesNotExist:
            return False


class AdminPermissionClass(BasePermission):
    """
    Check specific admin permissions
    """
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
    Decorator to require admin authentication on a view.
    
    Usage:
        @admin_required('manage_users')
        def my_admin_view(request):
            ...
    
    Args:
        permission: Optional specific permission to check
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            # Check if user is authenticated
            if not request.user or not request.user.is_authenticated:
                logger.warning("Unauthenticated admin access attempt")
                raise NotAuthenticated("Authentication required")
            
            # Check if user has admin profile
            try:
                admin_profile = AdminUser.objects.select_related('user').get(user=request.user)
            except AdminUser.DoesNotExist:
                logger.warning(f"Non-admin user attempted admin access: {request.user.email}")
                raise PermissionDenied("Admin access denied - user is not an admin")
            
            # Check if admin is active
            if not admin_profile.is_active:
                logger.warning(f"Inactive admin attempted access: {request.user.email}")
                raise PermissionDenied("Admin access denied - admin account is inactive")
            
            # Check specific permission if required
            if permission:
                if not admin_profile.has_permission(permission):
                    logger.warning(
                        f"Admin {request.user.email} attempted unauthorized action: {permission}"
                    )
                    raise PermissionDenied(f"Permission denied - you don't have '{permission}' permission")
            
            # Store admin profile in request for later use
            request.admin_profile = admin_profile
            
            # Call the view
            return view_func(request, *args, **kwargs)
        
        return wrapper
    return decorator


def admin_required_class_view(permission=None):
    """
    Decorator for class-based views to require admin authentication.
    Uses DRF's authentication classes to validate the token first.
    
    Usage:
        @admin_required_class_view('manage_users')
        class MyAdminView(APIView):
            authentication_classes = [TokenAuthentication]
            def get(self, request):
                ...
    """
    def decorator(view_class):
        # Add permission class if not already present
        if not hasattr(view_class, 'permission_classes'):
            view_class.permission_classes = []
        
        # Ensure IsActiveAdminUser permission is added
        if IsActiveAdminUser not in view_class.permission_classes:
            view_class.permission_classes = list(view_class.permission_classes) + [IsActiveAdminUser]
        
        original_dispatch = view_class.dispatch
        
        @wraps(original_dispatch)
        def new_dispatch(self, request, *args, **kwargs):
            # Call original dispatch first - this runs DRF's authentication
            try:
                # After DRF's authentication, check for admin profile
                if request.user and request.user.is_authenticated:
                    try:
                        admin_profile = AdminUser.objects.select_related('user').get(user=request.user)
                        request.admin_profile = admin_profile
                        
                        # Check specific permission if required
                        if permission:
                            if not admin_profile.has_permission(permission):
                                logger.warning(
                                    f"Admin {request.user.email} attempted unauthorized action: {permission}"
                                )
                                raise PermissionDenied(f"Permission denied - you don't have '{permission}' permission")
                    except AdminUser.DoesNotExist:
                        logger.warning(f"Non-admin user attempted admin access: {request.user.email}")
                        raise PermissionDenied("Admin access denied - user is not an admin")
                
                # Call original dispatch
                return original_dispatch(self, request, *args, **kwargs)
            except Exception as e:
                # Let DRF's exception handler deal with it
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
    """
    Decorator to log admin actions to the audit trail.
    
    Usage:
        @log_admin_action('user_create', 'User', description='New user created')
        def create_user(request):
            ...
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            try:
                # Call the view function
                response = view_func(request, *args, **kwargs)
                
                # Get admin profile if it exists
                admin_profile = getattr(request, 'admin_profile', None)
                
                # Determine if action was successful
                is_success = hasattr(response, 'status_code') and response.status_code < 400
                
                # Log the action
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
                    logger.info(
                        f"Admin action: {action} by {admin_profile.user.email} - {description}"
                    )
                
                return response
            
            except Exception as e:
                logger.error(f"Error in admin action '{action}': {str(e)}")
                raise
        
        return wrapper
    return decorator


def get_client_ip(request) -> str:
    """
    Get client IP address from request, considering proxies.
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip
