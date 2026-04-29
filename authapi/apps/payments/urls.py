from django.urls import path
from .views import (
    CreatePaymentIntentView,
    ConfirmPaymentView,
    PaymentIntentStatusView,
    CancelPaymentView,
    RefundPaymentView,
    GetPlansView,
    UserPlansView,
    StripeWebhookView,
    CreateCheckoutSessionView,
    ConfirmCheckoutSessionView,
)

urlpatterns = [
    path("payments/create-intent/", CreatePaymentIntentView.as_view(), name="create-payment-intent"),
    path("payments/confirm/", ConfirmPaymentView.as_view(), name="confirm-payment"),
    path("payments/status/", PaymentIntentStatusView.as_view(), name="payment-status"),
    path("payments/cancel/", CancelPaymentView.as_view(), name="cancel-payment"),
    path("payments/refund/", RefundPaymentView.as_view(), name="refund-payment"),
    path("payments/plans/", GetPlansView.as_view(), name="get-plans"),
    path("payments/user-plans/", UserPlansView.as_view(), name="user-plans"),
    path("webhooks/stripe/", StripeWebhookView.as_view(), name="stripe-webhook"),
    path("payments/create-checkout-session/", CreateCheckoutSessionView.as_view(), name="create-checkout-session"),
    path("payments/confirm-checkout-session/", ConfirmCheckoutSessionView.as_view(), name="confirm-checkout-session"),
]
