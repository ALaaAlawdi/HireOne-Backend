"""
URL routes for admin endpoints
Organized separately for security and maintenance
"""
from django.urls import path
from ..apps.adminpanel.views import (
    AdminLoginView,
    AdminLogoutView,
    AdminVerifyView,
    AdminManageAdminsView,
)

app_name = 'admin'

urlpatterns = [
    # ────────────────────────────────────────────────────────────
    # AUTHENTICATION
    # ────────────────────────────────────────────────────────────
    path(
        'auth/login/',
        AdminLoginView.as_view(),
        name='admin-login',
    ),
    path(
        'auth/logout/',
        AdminLogoutView.as_view(),
        name='admin-logout',
    ),
    path(
        'auth/verify/',
        AdminVerifyView.as_view(),
        name='admin-verify',
    ),

    # ────────────────────────────────────────────────────────────
    # ADMIN MANAGEMENT
    # ────────────────────────────────────────────────────────────
    path(
        'admins/',
        AdminManageAdminsView.as_view(),
        name='manage-admins',
    ),
]
