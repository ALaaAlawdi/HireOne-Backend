from django.urls import path
from .views import (
    UserSignupView,
    UserLoginView,
    UserResumeView,
    SaveUserPreferencesView,
    SaveUserFormView,
    UserJobsView,
)

urlpatterns = [
    path('auth/signup/', UserSignupView.as_view(), name='signup'),
    path('auth/login/', UserLoginView.as_view(), name='login'),
    path('resume/', UserResumeView.as_view(), name='user-resume'),
    path('preferences/', SaveUserPreferencesView.as_view(), name='save-user-preferences'),
    path('form/details/', SaveUserFormView.as_view(), name='save-user-details-form'),
    path('jobs/', UserJobsView.as_view(), name='user-jobs'),
]