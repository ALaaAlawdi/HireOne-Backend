from django.urls import path
from .views import (
    UserSignupView,
    UserLoginView,
    # UserResumeView,
    UserPreferencesView,
    RenderUserPreferencesForm,
    UpdateUserPrefrencesView,
    UserJobsView,
    UploadUserResumeView,
    UserLinkedInAccountView,
    UserResumeView,

    UploadCVView,
    # RetrieveCVView,
    # SaveUserPreferencesView,
    # SaveUserDetailsFormView,
    # SaveScrapedJobsView,
    GetScrapedJobsView,
    ExtractAndSaveResumeView,
    GenerateJobTitlesView , 
    GenerateUserPreferencesView,
    JobSearchView,
    RunScraperView,
    UserReportsView,
    GenerateReportView
)

urlpatterns = [
    path("auth/signup/", UserSignupView.as_view(), name="signup"),
    path("auth/login/", UserLoginView.as_view(), name="login"),
    path("accounts/", UserLinkedInAccountView.as_view(), name="user-linkedin-credentials"),
    path("resume/", UserResumeView.as_view(), name="user-resume"),
    path("preferences/", UserPreferencesView.as_view(), name="user-preferences"),
    path("preferences/update/", UpdateUserPrefrencesView.as_view(), name="update-user-preferences"),
    path("preferences/get-form/", RenderUserPreferencesForm.as_view(), name="update-user-preferences-form"),
    path("jobs/", UserJobsView.as_view(), name="user-jobs"),
    path("user/report-frequency/", UserReportsView.as_view(), name="user-report-frequency"),
    path("user/generate-report/", GenerateReportView.as_view(), name="user-generate-report"),
    path("run-scraper/", RunScraperView.as_view(), name="run-scraper"),
    path('cv/extract/', ExtractAndSaveResumeView.as_view(), name='extract-cv'),
    path('reference/generate/', GenerateUserPreferencesView.as_view(), name='generate-reference'),
]
