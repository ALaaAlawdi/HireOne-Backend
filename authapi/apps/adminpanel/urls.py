from django.urls import path
from .views import AdminUsersView

urlpatterns = [
    path("admin-users/", AdminUsersView.as_view(), name="admin-users"),
]
