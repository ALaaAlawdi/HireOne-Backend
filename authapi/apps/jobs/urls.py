from django.urls import path
from .views import (
    UserJobsView,
    GetUSerJobsForWebView,
    RunScraperView,
    UserScraperLogsView,
    JobsLogs,
)

urlpatterns = [
    path("jobs/", UserJobsView.as_view(), name="user-jobs"),
    path("jobs_for_web/", GetUSerJobsForWebView.as_view(), name="user-jobs_for_web"),
    path("jobs/logs/", JobsLogs.as_view(), name="jobs-logs"),
    path("run-scraper/", RunScraperView.as_view(), name="run-scraper"),
    path("get-scraper-logs/", UserScraperLogsView.as_view(), name="scraper-logs"),
]
