from django.urls import path
from .views import (
    UserSignupView,
    UserLoginView,
    UserPreferencesView,
    RenderUserPreferencesForm,
    UpdateUserPrefrencesView,
    UserJobsView,
    UserLinkedInAccountView,
    UserResumeView,
    ChatbotAPIView,
    ExtractAndSaveResumeView,
    GenerateUserPreferencesView,
    JobSearchEasyApplyView,
    JobNotEasyApplyView,
    RunScraperView,
    UserReportsView,
    GenerateReportView,
    UserScraperLogsView,
    RenderUserPreferencesForm,
    ScraperViewToGetUserResume,
    GoogleSignInView,
)

urlpatterns = [
    path("auth/signup/", UserSignupView.as_view(), name="signup"),
    path("google/signin/", GoogleSignInView.as_view(), name="google-signin"),
    path("google/callback/", GoogleSignInView.as_view(), name="google-callback"),
    path("auth/", UserSignupView.as_view(), name="signup"),
    path("auth/login/", UserLoginView.as_view(), name="login"),
    path(
        "accounts/", UserLinkedInAccountView.as_view(), name="user-linkedin-credentials"
    ),
    path("resume/", UserResumeView.as_view(), name="user-resume"),
    path('resume/extract/', ExtractAndSaveResumeView.as_view(), name='extract-cv'),
    path('resume/get/', ScraperViewToGetUserResume.as_view(), name="scraper-view-to-get-user-resume"),
    path("preferences/", UserPreferencesView.as_view(), name="user-preferences"),
    path(
        "preferences/update/",
        UpdateUserPrefrencesView.as_view(),
        name="update-user-preferences",
    ),
    path(
        "preferences/get-form/",
        RenderUserPreferencesForm.as_view(),
        name="update-user-preferences-form",
    ),
    path("jobs/", UserJobsView.as_view(), name="user-jobs"),
    path(
        "user/report-frequency/",
        UserReportsView.as_view(),
        name="user-report-frequency",
    ),
    path(
        "user/generate-report/",
        GenerateReportView.as_view(),
        name="user-generate-report",
    ),
    path("run-scraper/", RunScraperView.as_view(), name="run-scraper"),
    path("get-scraper-logs/", UserScraperLogsView.as_view(), name="scraper-logs"),
    path(
        "reference/generate/",
        GenerateUserPreferencesView.as_view(),
        name="generate-reference",
    ),
    path(
        "jobs/easyapply/",
        JobSearchEasyApplyView.as_view(),
        name="research-easyapply-jobs",
    ),
    path(
        "jobs/noteasyapply/",
        JobNotEasyApplyView.as_view(),
        name="search-noteasyapply-jobs",
    ),
    path("chatbot/", ChatbotAPIView.as_view(), name="easy-apply-chatbot"),
]
