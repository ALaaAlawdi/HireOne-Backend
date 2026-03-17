from django.urls import path
from .views import (
    GoogleSignInView,
    GoogleEmailAccessView,
    UserSignupView,
    UserLoginView,
    ChangePasswordView,
    GetUserEmailView,
    GmailMessagesView,
    GmailStatusView,
)

urlpatterns = [
    path("auth/signup/", UserSignupView.as_view(), name="signup"),
    path("signup/", UserSignupView.as_view(), name="signup-alt"),
    path("login/", UserLoginView.as_view(), name="login"),
    path("email/", GetUserEmailView.as_view(), name="email"),
    path("change_password/", ChangePasswordView.as_view(), name="change_password"),
    path("google/signin/", GoogleSignInView.as_view(), name="google-signin"),
    path("google/callback/", GoogleSignInView.as_view(), name="google-callback"),
    path("google/gmail/authorize/", GoogleEmailAccessView.as_view(), name="gmail-authorize"),
    path("google/gmail/callback/", GoogleEmailAccessView.as_view(), name="gmail-callback"),
    path("get-message-code/", GmailMessagesView.as_view(), name="message-code"),
    path("gmail/status/", GmailStatusView.as_view(), name="gmail-status"),
]
