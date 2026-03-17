from django.urls import path
from .views import (
    PublicPlansView,
    AddPlanView,
    UserPlansSubscribingView,
)

urlpatterns = [
    path("public/plans/", PublicPlansView.as_view(), name="public-plans"),
    path("plans/", AddPlanView.as_view(), name="plans"),
    path("plan/subscribe/", UserPlansSubscribingView.as_view(), name="subscribe"),
]
