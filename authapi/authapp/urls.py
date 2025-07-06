from django.urls import path
from .views import SignupView, LoginView , GenerateJobTitlesView , UploadResumeView , ExtractResumeView, JobSearchView , UserFileUploadView , ExtractAndSaveResumeView

urlpatterns = [
    path('signup/', SignupView.as_view(), name='signup'),
    path('login/', LoginView.as_view(), name='login'),
    path('generate_job_titles/', GenerateJobTitlesView.as_view(), name='generate_job_titles'),
    path('upload_resume/', UploadResumeView.as_view(), name='upload_resume'),
    path('extract_resume/', ExtractResumeView.as_view(), name='extract_resume'),
    path('search_jobs/', JobSearchView.as_view(), name='search_jobs'),
    path('upload_user_file/', UserFileUploadView.as_view(), name='upload_user_file'),
    path('extract_and_save_resume/', ExtractAndSaveResumeView.as_view(), name='extract_and_save_resume'),

    
]