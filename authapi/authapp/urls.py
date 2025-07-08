from django.urls import path
from .views import (
    UserSignupView,
    UserLoginView,
    # UserResumeView,
    UserPreferencesView,
    UpdateUserPrefrencesView,
    UserJobsView,
    UploadUserResumeView,
    # RetrieveCVView,
    # SaveUserPreferencesView,
    # SaveUserDetailsFormView,
    # SaveScrapedJobsView,
    GetScrapedJobsView,
    ExtractAndSaveResumeView,
    GenerateJobTitlesView , 
    GenerateUserPreferencesView,
    JobSearchView
)

urlpatterns = [
    path("auth/signup/", UserSignupView.as_view(), name="signup"),
    path("auth/login/", UserLoginView.as_view(), name="login"),
    # path("resume/", UserResumeView.as_view(), name="user-resume"),
    path("preferences/", UserPreferencesView.as_view(), name="save-user-preferences"),
    path("user/form/", UpdateUserPrefrencesView.as_view(), name="user-form"),
    path("jobs/", UserJobsView.as_view(), name="user-jobs"),

    path("cv/upload/", UploadUserResumeView.as_view(), name="upload-cv"),
    # path("cv/retrieve/", RetrieveCVView.as_view(), name="retrieve-cv"),

    # path('preferences/', SaveUserPreferencesView.as_view(), name='save-user-preferences'),
    # path('form/details/', SaveUserDetailsFormView.as_view(), name='save-user-details-form'),

    # path('jobs/save/', SaveScrapedJobsView.as_view(), name='save-scraped-jobs'),
    path('jobs/', GetScrapedJobsView.as_view(), name='get-scraped-jobs'),
    path('jobs/generate/', GenerateJobTitlesView.as_view(), name='generate-jobs-titles'),
    path('jobs/research/', JobSearchView.as_view(), name='research-jobs'),

    path('cv/extract/', ExtractAndSaveResumeView.as_view(), name='extract-cv'),

    path('reference/generate/', GenerateUserPreferencesView.as_view(), name='generate-reference'),

]
