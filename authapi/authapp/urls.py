from django.urls import path
from .views import (
    SignupView,
    LoginView,
    UploadCVView,
    # RetrieveCVView,
    SaveUserPreferencesView,
    SaveUserDetailsFormView,
    SaveScrapedJobsView,
    GetScrapedJobsView,
    ExtractAndSaveResumeView,
    GenerateJobTitlesView , 
    GenerateUserPreferencesView,
    JobSearchView
)

urlpatterns = [
    path('auth/signup/', SignupView.as_view(), name='signup'),
    path('auth/login/', LoginView.as_view(), name='login'),

    path('cv/upload/', UploadCVView.as_view(), name='upload-cv'),
    # path('cv/retrieve/', RetrieveCVView.as_view(), name='retrieve-cv'),

    path('preferences/', SaveUserPreferencesView.as_view(), name='save-user-preferences'),
    path('form/details/', SaveUserDetailsFormView.as_view(), name='save-user-details-form'),

    path('jobs/save/', SaveScrapedJobsView.as_view(), name='save-scraped-jobs'),
    path('jobs/', GetScrapedJobsView.as_view(), name='get-scraped-jobs'),
    path('jobs/generate/', GenerateJobTitlesView.as_view(), name='generate-jobs-titles'),
    path('jobs/research/', JobSearchView.as_view(), name='research-jobs'),

    path('cv/extract/', ExtractAndSaveResumeView.as_view(), name='extract-cv'),

    path('reference/generate/', GenerateUserPreferencesView.as_view(), name='generate-reference'),

]