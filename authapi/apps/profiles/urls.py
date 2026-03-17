from django.urls import path
from .views import (
    UserResumeView,
    ExtractAndSaveResumeView,
    GenerateUserPreferencesView,
    UserPreferencesView,
    RenderUserPreferencesForm,
    UpdateUserPrefrencesView,
    UpdateUserPrefrencesFromWebView,
    UpdateUserDetailsView,
    ChatbotAPIView,
    UserCommonQuestionsView,
    UserAccountStatusView,
    UserRagFilesView,
    UserSteelProfileView,
)

urlpatterns = [
    path("resume/", UserResumeView.as_view(), name="user-resume"),
    path("resume/extract/", ExtractAndSaveResumeView.as_view(), name="extract-cv"),
    path("preferences/", UserPreferencesView.as_view(), name="user-preferences"),
    path("preferences/update/", UpdateUserPrefrencesView.as_view(), name="update-user-preferences"),
    path("preferences/get-form/", RenderUserPreferencesForm.as_view(), name="update-user-preferences-form"),
    path("update_preferences/", UpdateUserPrefrencesFromWebView.as_view(), name="update_preferences"),
    path("details/", UpdateUserDetailsView.as_view(), name="user_details"),
    path("chatbot/", ChatbotAPIView.as_view(), name="easy-apply-chatbot"),
    path("common-questions/", UserCommonQuestionsView.as_view(), name="common-questions"),
    path("account-status/", UserAccountStatusView.as_view(), name="Account Status"),
    path("rag_file/", UserRagFilesView.as_view(), name="rag-files"),
    path("steel/profile/", UserSteelProfileView.as_view(), name="user-steel-profile"),
    path("reference/generate/", GenerateUserPreferencesView.as_view(), name="generate-reference"),
]
