from django.urls import path
from django.conf.urls.static import static
from django.conf import settings
from .views import *
from .stripe_views import (
    CreatePaymentIntentView,
    ConfirmPaymentView,
    PaymentIntentStatusView,
    CancelPaymentView,
    RefundPaymentView,
    GetPlansView,
    UserPlansView,
)
from .stripe_webhooks import StripeWebhookView

urlpatterns = [
    path("auth/signup/", UserSignupView.as_view(), name="signup"),
    path("google/signin/", GoogleSignInView.as_view(), name="google-signin"),
    path("google/callback/", GoogleSignInView.as_view(), name="google-callback"),
     path("google/gmail/authorize/", GoogleEmailAccessView.as_view(), name="gmail-authorize"),
    path("google/gmail/callback/", GoogleEmailAccessView.as_view(), name="gmail-callback"),
    path("signup/", UserSignupView.as_view(), name="signup"),
    path("verify-email/", VerifyEmailView.as_view(), name="verify-email"),
    path("resend-verification/", ResendVerificationView.as_view(), name="resend-verification"),
    path("login/", UserLoginView.as_view(), name="login"),
    path("email/", GetUserEmailView.as_view(), name="email"),
    path("change_password/", ChangePasswordView.as_view(), name="change_password"),
    path(
        "accounts/", UserLinkedInAccountView.as_view(), name="user-linkedin-credentials"
    ),
    path(
        "accounts/get/",
        ScraperViewToGetLinkedInAccountCredentials.as_view(),
        name="scraper-view-to-get-linkedin-credentials",
    ),
    path("resume/", UserResumeView.as_view(), name="user-resume"),
    path("resume/extract/", ExtractAndSaveResumeView.as_view(), name="extract-cv"),
    path(
        "resume/get/",
        ScraperViewToGetUserResume.as_view(),
        name="scraper-view-to-get-user-resume", 
    ),
    path("preferences/", UserPreferencesView.as_view(), name="user-preferences"),
    path("details/", UpdateUserDetailsView.as_view(), name="user_details"), 
    path(
        "preferences/update/",
        UpdateUserPrefrencesView.as_view(),
        name="update-user-preferences",
    ), 
    path(
        "update_preferences/",
        UpdateUserPrefrencesFromWebView.as_view(),
        name="update_preferences",
    ),
    path(
        "preferences/get-form/",
        RenderUserPreferencesForm.as_view(),
        name="update-user-preferences-form",
    ),
    path("jobs/", UserJobsView.as_view(), name="user-jobs"),
    path("jobs_for_web/", GetUSerJobsForWebView.as_view(), name="user-jobs_for_web"),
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
    path("smooth-apply/", RunExternalScraperView.as_view(), name="smooth-apply"),
    path("smooth-apply/prompt/", SmoothApplyPromptView.as_view(), name="smooth-apply-prompt"),
    path("get-scraper-logs/", UserScraperLogsView.as_view(), name="scraper-logs"),
    path(
        "reference/generate/",
        GenerateUserPreferencesView.as_view(),
        name="generate-reference",
    ),
    path(
        "jobs/logs/",
        JobsLogs.as_view(),
        name="jobs-logs"
    ),
    path(
        "chatbot/", 
        ChatbotAPIView.as_view(), 
        name="easy-apply-chatbot"
    ),
    path(
        "plans/",
        AddPlanView.as_view(), 
        name="plans"
    ),
    path(
        "plan/subscribe/", 
        UserPlansSubscribingView.as_view(),
        name="subscribe"
    ),  
    path(
        "public/plans/",
        PublicPlansView.as_view(),
        name="public-plans"
    ),
    path(
        "common-questions/",
        UserCommonQuestionsView.as_view(),
         name="common-questions"
    ),
    # anlaystics 
    path(
        "anlaystics/" , 
        UserAnalayticsView.as_view(),
        name="analytics"
    ),
    path(
        "account-status/",
        UserAccountStatusView.as_view(),
        name="Account Status"
    ),
    path(
        "get-message-code/",
          GmailMessagesView.as_view(),
            name="message-code"),

    path("gmail/status/" ,
          GmailStatusView.as_view(),
            name="gmail-status"),

    path("user-stats/",
          UserStatsView.as_view(),
                 name="user-stats"),
    path("admin-users/", 
         AdminUsersView.as_view(), 
         name="admin-users"),

    path("rag_file/" , 
         UserRagFilesView.as_view(),
          name="rag-files"
         ),
    path("steel/profile/", 
         UserSteelProfileView.as_view(), 
            name="user-steel-profile"),

    # ────────────────────────────────────────────────────────────
    # STRIPE PAYMENT ENDPOINTS
    # ────────────────────────────────────────────────────────────
    path("payments/create-intent/", 
         CreatePaymentIntentView.as_view(), 
         name="create-payment-intent"),
    
    path("payments/confirm/", 
         ConfirmPaymentView.as_view(), 
         name="confirm-payment"),
    
    path("payments/status/", 
         PaymentIntentStatusView.as_view(), 
         name="payment-status"),
    
    path("payments/cancel/", 
         CancelPaymentView.as_view(), 
         name="cancel-payment"),
    
    path("payments/refund/", 
         RefundPaymentView.as_view(), 
         name="refund-payment"),
    
    path("payments/plans/", 
         GetPlansView.as_view(), 
         name="get-plans"),
    
    path("payments/user-plans/", 
         UserPlansView.as_view(), 
         name="user-plans"),
    
    path("webhooks/stripe/", 
         StripeWebhookView.as_view(), 
         name="stripe-webhook"),

    
    
]+ static( settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)