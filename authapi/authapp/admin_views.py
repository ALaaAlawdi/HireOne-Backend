"""
Secure admin authentication and management views
Separate from user views for better organization and security
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.utils import timezone
from django.db.models import Q

from .models import AdminUser, AdminAuditLog, AdminRole
from .admin_permissions import (
    admin_required_class_view,
    log_admin_action,
    get_client_ip,
)
from .utils import build_response
from .logger import setup_logger

logger = setup_logger(__name__)


class AdminLoginView(APIView):
    """
    Secure admin login endpoint.
    
    POST /api/auth/admin/login/
    {
        "email": "admin@example.com",
        "password": "secure_password"
    }
    
    Returns:
    {
        "message": "Admin login successful",
        "status": true,
        "status_code": 200,
        "response": {
            "token": "admin_token_here",
            "admin": {
                "id": 1,
                "email": "admin@example.com",
                "role": "super_admin",
                "name": "Admin Name"
            }
        }
    }
    """

    def post(self, request):
        try:
            email = request.data.get("email")
            password = request.data.get("password")

            # Validate input
            if not email or not password:
                logger.warning("Admin login attempt with missing credentials")
                return build_response(
                    message="Email and password are required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Get user by email (handle multiple matches by trying to authenticate)
            users = User.objects.filter(email=email)
            
            if not users.exists():
                logger.warning(f"Admin login attempt with non-existent email: {email}")
                return build_response(
                    message="Invalid email or password",
                    status=False,
                    status_code=401,
                    http_status_code=status.HTTP_401_UNAUTHORIZED,
                )

            # Try to authenticate with each user that has this email
            user = None
            for candidate_user in users:
                authenticated_user = authenticate(username=candidate_user.username, password=password)
                if authenticated_user:
                    user = authenticated_user
                    break

            if not user:
                logger.warning(f"Failed admin login attempt for email: {email}")
                return build_response(
                    message="Invalid email or password",
                    status=False,
                    status_code=401,
                    http_status_code=status.HTTP_401_UNAUTHORIZED,
                )

            # Check if user has admin profile
            try:
                admin_profile = AdminUser.objects.select_related('user').get(user=user)
            except AdminUser.DoesNotExist:
                logger.warning(f"Non-admin user login attempt: {email}")
                return build_response(
                    message="Access denied - user is not an admin",
                    status=False,
                    status_code=403,
                    http_status_code=status.HTTP_403_FORBIDDEN,
                )

            # Check if admin is active
            if not admin_profile.is_active:
                logger.warning(f"Inactive admin login attempt: {email}")
                return build_response(
                    message="Access denied - admin account is inactive",
                    status=False,
                    status_code=403,
                    http_status_code=status.HTTP_403_FORBIDDEN,
                )

            # Create/get token
            token, _ = Token.objects.get_or_create(user=user)

            # Update login info
            admin_profile.last_login_at = timezone.now()
            admin_profile.last_ip_address = get_client_ip(request)
            admin_profile.save()

            # Log the action
            AdminAuditLog.objects.create(
                admin_user=admin_profile,
                action='login',
                description=f'Admin login from IP: {get_client_ip(request)}',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                status='success',
            )

            logger.info(f"Successful admin login for: {email}")

            return build_response(
                message="Admin login successful",
                status=True,
                status_code=200,
                response={
                    "token": token.key,
                    "admin": {
                        "id": user.id,
                        "email": user.email,
                        "role": admin_profile.role,
                        "name": f"{user.first_name} {user.last_name}".strip() or user.username,
                    },
                },
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Admin login error: {str(e)}")
            return build_response(
                message="An error occurred during login",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class AdminLogoutView(APIView):
    """
    Admin logout endpoint.
    
    POST /api/auth/admin/logout/
    Authorization: Token admin_token_here
    
    Returns:
    {
        "message": "Logout successful",
        "status": true,
        "status_code": 200
    }
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            # Check if user is admin
            try:
                admin_profile = AdminUser.objects.get(user=request.user)
            except AdminUser.DoesNotExist:
                return build_response(
                    message="Not an admin user",
                    status=False,
                    status_code=403,
                    http_status_code=status.HTTP_403_FORBIDDEN,
                )

            # Log logout
            AdminAuditLog.objects.create(
                admin_user=admin_profile,
                action='logout',
                description=f'Admin logout from IP: {get_client_ip(request)}',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                status='success',
            )

            # Delete token
            try:
                request.user.auth_token.delete()
            except Exception:
                logger.debug("No auth token found during admin logout")

            logger.info(f"Admin logout: {request.user.email}")

            return build_response(
                message="Logout successful",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Admin logout error: {str(e)}")
            return build_response(
                message="An error occurred during logout",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


@admin_required_class_view()
class AdminVerifyView(APIView):
    """
    Verify admin token and get admin info.
    
    GET /api/auth/admin/verify/
    Authorization: Token admin_token_here
    
    Returns:
    {
        "message": "Admin verified",
        "status": true,
        "status_code": 200,
        "response": {
            "admin": {
                "id": 1,
                "email": "admin@example.com",
                "role": "super_admin",
                "name": "Admin Name",
                "is_active": true,
                "last_login_at": "2026-02-07T10:30:00Z"
            }
        }
    }
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            # Get admin profile from authenticated user
            admin_profile = AdminUser.objects.select_related('user').get(user=request.user)
            
            return build_response(
                message="Admin verified",
                status=True,
                status_code=200,
                response={
                    "admin": {
                        "id": admin_profile.user.id,
                        "email": admin_profile.user.email,
                        "role": admin_profile.role,
                        "name": f"{admin_profile.user.first_name} {admin_profile.user.last_name}".strip()
                        or admin_profile.user.username,
                        "is_active": admin_profile.is_active,
                        "last_login_at": admin_profile.last_login_at.isoformat()
                        if admin_profile.last_login_at
                        else None,
                    },
                },
                http_status_code=status.HTTP_200_OK,
            )
        except AdminUser.DoesNotExist:
            logger.error(f"Admin profile not found for user: {request.user.email}")
            return build_response(
                message="Admin profile not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            logger.error(f"Admin verify error: {str(e)}")
            return build_response(
                message="Error verifying admin",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


@admin_required_class_view('manage_users')
class AdminManageAdminsView(APIView):
    """
    Manage admin users (create, update, list).
    
    GET /api/admin/admins/                    -> List all admins
    POST /api/admin/admins/                   -> Create new admin
    PUT /api/admin/admins/{admin_id}/         -> Update admin
    DELETE /api/admin/admins/{admin_id}/      -> Deactivate admin
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """List all admin users"""
        try:
            admins = AdminUser.objects.select_related('user').all().order_by('-created_at')
            
            admin_list = [
                {
                    "id": admin.id,
                    "user_id": admin.user.id,
                    "email": admin.user.email,
                    "name": f"{admin.user.first_name} {admin.user.last_name}".strip() or admin.user.username,
                    "role": admin.role,
                    "is_active": admin.is_active,
                    "last_login_at": admin.last_login_at.isoformat() if admin.last_login_at else None,
                    "created_at": admin.created_at.isoformat(),
                }
                for admin in admins
            ]

            return build_response(
                message="Admins retrieved successfully",
                status=True,
                status_code=200,
                response={"admins": admin_list},
                http_status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            logger.error(f"Error listing admins: {str(e)}")
            return build_response(
                message="Error retrieving admins",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def post(self, request):
        """Create a new admin"""
        try:
            user_id = request.data.get("user_id")
            role = request.data.get("role", AdminRole.ADMIN)

            if not user_id:
                return build_response(
                    message="user_id is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Get user
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return build_response(
                    message="User not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Check if already admin
            if AdminUser.objects.filter(user=user).exists():
                return build_response(
                    message="User is already an admin",
                    status=False,
                    status_code=409,
                    http_status_code=status.HTTP_409_CONFLICT,
                )

            # Create admin profile
            admin_profile = AdminUser.objects.create(
                user=user,
                role=role,
                is_active=True,
            )

            # Mark user as staff
            user.is_staff = True
            user.save()

            # Log action
            AdminAuditLog.objects.create(
                admin_user=request.admin_profile,
                action='user_create',
                resource_type='AdminUser',
                resource_id=admin_profile.id,
                description=f'Created admin: {user.email} with role: {role}',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                status='success',
            )

            logger.info(f"New admin created: {user.email} by {request.user.email}")

            return build_response(
                message="Admin created successfully",
                status=True,
                status_code=201,
                response={
                    "admin": {
                        "id": admin_profile.id,
                        "user_id": user.id,
                        "email": user.email,
                        "role": admin_profile.role,
                        "is_active": admin_profile.is_active,
                    }
                },
                http_status_code=status.HTTP_201_CREATED,
            )

        except Exception as e:
            logger.error(f"Error creating admin: {str(e)}")
            return build_response(
                message="Error creating admin",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def put(self, request):
        """Update admin role and status"""
        try:
            admin_id = request.data.get("admin_id")
            role = request.data.get("role")
            is_active = request.data.get("is_active")

            if not admin_id:
                return build_response(
                    message="admin_id is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                admin_profile = AdminUser.objects.get(id=admin_id)
            except AdminUser.DoesNotExist:
                return build_response(
                    message="Admin not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Update fields
            changes = {}
            if role and role != admin_profile.role:
                changes['role'] = {'old': admin_profile.role, 'new': role}
                admin_profile.role = role

            if is_active is not None and is_active != admin_profile.is_active:
                changes['is_active'] = {'old': admin_profile.is_active, 'new': is_active}
                admin_profile.is_active = is_active

            admin_profile.save()

            # Log action
            AdminAuditLog.objects.create(
                admin_user=request.admin_profile,
                action='user_update',
                resource_type='AdminUser',
                resource_id=admin_profile.id,
                description=f'Updated admin: {admin_profile.user.email}',
                changes=changes,
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                status='success',
            )

            logger.info(f"Admin updated: {admin_profile.user.email} by {request.user.email}")

            return build_response(
                message="Admin updated successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Error updating admin: {str(e)}")
            return build_response(
                message="Error updating admin",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def delete(self, request):
        """Deactivate an admin"""
        try:
            admin_id = request.data.get("admin_id")

            if not admin_id:
                return build_response(
                    message="admin_id is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                admin_profile = AdminUser.objects.get(id=admin_id)
            except AdminUser.DoesNotExist:
                return build_response(
                    message="Admin not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Deactivate (don't delete)
            admin_profile.is_active = False
            admin_profile.save()

            # Log action
            AdminAuditLog.objects.create(
                admin_user=request.admin_profile,
                action='user_delete',
                resource_type='AdminUser',
                resource_id=admin_profile.id,
                description=f'Deactivated admin: {admin_profile.user.email}',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                status='success',
            )

            logger.info(f"Admin deactivated: {admin_profile.user.email} by {request.user.email}")

            return build_response(
                message="Admin deactivated successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Error deactivating admin: {str(e)}")
            return build_response(
                message="Error deactivating admin",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
