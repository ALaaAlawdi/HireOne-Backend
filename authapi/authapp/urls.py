from django.urls import path
from .views import (
    UserSignupView,
    UserLoginView,
    # UserResumeView,
    UserPreferencesView,
    UpdateUserPrefrencesView,
    UserJobsView,
    # UploadUserResumeView,
    UserLinkedInAccountView,
    UserResumeView,
    ChatbotAPIView,
    # UploadCVView,
    # RetrieveCVView,
    # SaveUserPreferencesView,
    # SaveUserDetailsFormView,
    # SaveScrapedJobsView,
    GetScrapedJobsView,
    ExtractAndSaveResumeView,
    GenerateUserPreferencesView,
    JobSearchEasyApplyView,
    JobNotEasyApplyView,
    RunScraperView,
    UserReportsView,
    GenerateReportView
)

urlpatterns = [
    path("auth/signup/", UserSignupView.as_view(), name="signup"),
    path("auth/login/", UserLoginView.as_view(), name="login"),
    path("accounts/", UserLinkedInAccountView.as_view(), name="user-linkedin-credentials"),
    path("resume/", UserResumeView.as_view(), name="user-resume"),
    path("preferences/", UserPreferencesView.as_view(), name="save-user-preferences"),
    path("jobs/", UserJobsView.as_view(), name="user-jobs"),

    # path("cv/upload/", UploadUserResumeView.as_view(), name="upload-cv"),
    # path("cv/retrieve/", RetrieveCVView.as_view(), name="retrieve-cv"),

    # path('preferences/', SaveUserPreferencesView.as_view(), name='save-user-preferences'),
    # path('form/details/', SaveUserDetailsFormView.as_view(), name='save-user-details-form'),

    # path('jobs/save/', SaveScrapedJobsView.as_view(), name='save-scraped-jobs'),
    path('jobs/', GetScrapedJobsView.as_view(), name='get-scraped-jobs'),
    path('jobs/easyapply/', JobSearchEasyApplyView.as_view(), name='research-easyapply-jobs'),
    path('jobs/noteasyapply/', JobNotEasyApplyView.as_view() , name='search-noteasyapply-jobs'),

    path('cv/extract/', ExtractAndSaveResumeView.as_view(), name='extract-cv'),
    path('reference/generate/', GenerateUserPreferencesView.as_view(), name='generate-reference'),
    path("user/form/", UpdateUserPrefrencesView.as_view(), name="user-form"),
    path("user/report-frequency/", UserReportsView.as_view(), name="user-report"),
    path("user/generate-report/", GenerateReportView.as_view(), name="user-report"),
    path("run-scraper/", RunScraperView.as_view(), name="run-scraper"),

    path("user/chatbot/", ChatbotAPIView.as_view(), name="user-chatbot"),


]
