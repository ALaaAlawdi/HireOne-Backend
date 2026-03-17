from django.urls import path
from .views import (
    UserReportsView,
    GenerateReportView,
    UserAnalayticsView,
    UserStatsView,
)

urlpatterns = [
    path("user/report-frequency/", UserReportsView.as_view(), name="user-report-frequency"),
    path("user/generate-report/", GenerateReportView.as_view(), name="user-generate-report"),
    path("anlaystics/", UserAnalayticsView.as_view(), name="analytics"),
    path("user-stats/", UserStatsView.as_view(), name="user-stats"),
]
