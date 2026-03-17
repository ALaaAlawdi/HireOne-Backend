"""
Admin-namespaced URL routes — mounted at /api/admin/ in authapi/urls.py
"""
from django.urls import path
from .views import (
    AdminLoginView,
    AdminLogoutView,
    AdminVerifyView,
    AdminManageAdminsView,
)

app_name = "admin"

urlpatterns = [
    path("auth/login/", AdminLoginView.as_view(), name="admin-login"),
    path("auth/logout/", AdminLogoutView.as_view(), name="admin-logout"),
    path("auth/verify/", AdminVerifyView.as_view(), name="admin-verify"),
    path("admins/", AdminManageAdminsView.as_view(), name="manage-admins"),
]
