from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.contrib.auth.models import User
import stripe
import json
from django.conf import settings
from django.http import HttpResponse

from apps.payments.services import StripeService
from apps.subscriptions.models import Plans, UserPlans
from apps.payments.models import StripePaymentIntent
from apps.core.logger import setup_logger
from authapp.utils import build_response

logger = setup_logger(__name__)
stripe.api_key = settings.STRIPE_API_KEY


class CreatePaymentIntentView(APIView):
    """
    Create a Stripe payment intent for purchasing a plan.

    POST /api/payments/create-intent/
    {
        "plan_id": 1,
    }
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            plan_id = request.data.get("plan_id")

            if not plan_id:
                return build_response(
                    message="Plan ID is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Get the plan
            try:
                plan = Plans.objects.get(id=plan_id)
            except Plans.DoesNotExist:
                return build_response(
                    message="Plan not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Create payment intent
            payment_data, stripe_payment = StripeService.create_payment_intent(
                user=request.user,
                plan_id=plan_id,
                amount=plan.price,
                currency=settings.STRIPE_CURRENCY,
            )

            return build_response(
                message="Payment intent created successfully",
                status=True,
                status_code=200,
                response=payment_data,
                http_status_code=status.HTTP_200_OK,
            )

        except stripe.error.StripeError as e:
            logger.error(f"Stripe error: {str(e)}")
            return build_response(
                message=f"Stripe error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except Exception as e:
            logger.error(f"Error creating payment intent: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ConfirmPaymentView(APIView):
    """
    Confirm a Stripe payment intent.

    POST /api/payments/confirm/
    {
        "payment_intent_id": "pi_1234567890"
    }
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            payment_intent_id = request.data.get("payment_intent_id")

            if not payment_intent_id:
                return build_response(
                    message="Payment intent ID is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Confirm payment
            success = StripeService.confirm_payment_intent(payment_intent_id)

            if success:
                # Fetch the payment to get user plan info
                stripe_payment = StripePaymentIntent.objects.get(
                    stripe_payment_intent_id=payment_intent_id
                )

                return build_response(
                    message="Payment confirmed successfully",
                    status=True,
                    status_code=200,
                    response={
                        "payment_intent_id": payment_intent_id,
                        "status": "succeeded",
                        "user_plan_id": stripe_payment.user_plan.id if stripe_payment.user_plan else None,
                    },
                    http_status_code=status.HTTP_200_OK,
                )
            else:
                return build_response(
                    message="Payment is not yet succeeded",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

        except StripePaymentIntent.DoesNotExist:
            return build_response(
                message="Payment intent not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            logger.error(f"Error confirming payment: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PaymentIntentStatusView(APIView):
    """
    Get the status of a payment intent.

    GET /api/payments/status/?payment_intent_id=pi_1234567890
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            payment_intent_id = request.query_params.get("payment_intent_id")

            if not payment_intent_id:
                return build_response(
                    message="Payment intent ID is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Get from database
            try:
                stripe_payment = StripePaymentIntent.objects.get(
                    stripe_payment_intent_id=payment_intent_id
                )
            except StripePaymentIntent.DoesNotExist:
                return build_response(
                    message="Payment intent not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Also fetch from Stripe to get real-time status
            payment_intent = StripeService.retrieve_payment_intent(payment_intent_id)

            # Update database status
            stripe_payment.status = payment_intent.status
            stripe_payment.save()

            return build_response(
                message="Payment intent status retrieved",
                status=True,
                status_code=200,
                response={
                    "payment_intent_id": payment_intent_id,
                    "status": payment_intent.status,
                    "amount": float(stripe_payment.amount),
                    "currency": stripe_payment.currency,
                    "created_at": stripe_payment.created_at.isoformat(),
                },
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Error getting payment status: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class CancelPaymentView(APIView):
    """
    Cancel a payment intent.

    POST /api/payments/cancel/
    {
        "payment_intent_id": "pi_1234567890"
    }
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            payment_intent_id = request.data.get("payment_intent_id")

            if not payment_intent_id:
                return build_response(
                    message="Payment intent ID is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            success = StripeService.cancel_payment_intent(payment_intent_id)

            if success:
                return build_response(
                    message="Payment canceled successfully",
                    status=True,
                    status_code=200,
                    response={"payment_intent_id": payment_intent_id},
                    http_status_code=status.HTTP_200_OK,
                )
            else:
                return build_response(
                    message="Failed to cancel payment",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

        except Exception as e:
            logger.error(f"Error canceling payment: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class RefundPaymentView(APIView):
    """
    Refund a successful payment.

    POST /api/payments/refund/
    {
        "payment_intent_id": "pi_1234567890"
    }
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            payment_intent_id = request.data.get("payment_intent_id")

            if not payment_intent_id:
                return build_response(
                    message="Payment intent ID is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            success = StripeService.refund_payment(payment_intent_id)

            if success:
                return build_response(
                    message="Payment refunded successfully",
                    status=True,
                    status_code=200,
                    response={"payment_intent_id": payment_intent_id},
                    http_status_code=status.HTTP_200_OK,
                )
            else:
                return build_response(
                    message="Failed to refund payment",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

        except Exception as e:
            logger.error(f"Error refunding payment: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class CreateCheckoutSessionView(APIView):
    """
    Create a Stripe Checkout Session (hosted payment page).

    POST /api/payments/create-checkout-session/
    {
        "plan_id": 1,
        "success_url": "https://yoursite.com/plans?checkout=success&session_id={CHECKOUT_SESSION_ID}",
        "cancel_url": "https://yoursite.com/plans?checkout=cancelled"
    }
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            plan_id = request.data.get("plan_id")
            success_url = request.data.get("success_url")
            cancel_url = request.data.get("cancel_url")

            if not plan_id or not success_url or not cancel_url:
                return build_response(
                    message="plan_id, success_url, and cancel_url are required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                Plans.objects.get(id=plan_id)
            except Plans.DoesNotExist:
                return build_response(
                    message="Plan not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            session = StripeService.create_checkout_session(
                user=request.user,
                plan_id=plan_id,
                success_url=success_url,
                cancel_url=cancel_url,
            )

            return build_response(
                message="Checkout session created successfully",
                status=True,
                status_code=200,
                response={"checkout_url": session.url, "session_id": session.id},
                http_status_code=status.HTTP_200_OK,
            )

        except stripe.error.StripeError as e:
            logger.error(f"Stripe error: {str(e)}")
            return build_response(
                message=f"Stripe error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except Exception as e:
            logger.error(f"Error creating checkout session: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ConfirmCheckoutSessionView(APIView):
    """
    Confirm a Stripe Checkout Session and activate the user's plan.

    POST /api/payments/confirm-checkout-session/
    {
        "session_id": "cs_1234567890"
    }
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            session_id = request.data.get("session_id")

            if not session_id:
                return build_response(
                    message="session_id is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            success, result = StripeService.confirm_checkout_session(
                session_id=session_id,
                user=request.user,
            )

            if success:
                return build_response(
                    message="Subscription activated successfully",
                    status=True,
                    status_code=200,
                    response={"session_id": session_id, "status": "active"},
                    http_status_code=status.HTTP_200_OK,
                )
            else:
                return build_response(
                    message=result,
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

        except stripe.error.StripeError as e:
            logger.error(f"Stripe error: {str(e)}")
            return build_response(
                message=f"Stripe error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except Exception as e:
            logger.error(f"Error confirming checkout session: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class GetPlansView(APIView):
    """
    Get all available plans.

    GET /api/payments/plans/
    """

    def get(self, request):
        try:
            plans = Plans.objects.all().values(
                "id",
                "name",
                "description",
                "price",
                "duration",
                "created_at",
            )

            return build_response(
                message="Plans retrieved successfully",
                status=True,
                status_code=200,
                response=list(plans),
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Error getting plans: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class UserPlansView(APIView):
    """
    Get user's subscription plans.

    GET /api/payments/user-plans/
    """
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            user_plans = UserPlans.objects.filter(user=request.user).select_related(
                "plan"
            ).values(
                "id",
                "plan__name",
                "plan__price",
                "plan__duration",
                "start_date",
                "end_date",
                "is_active",
                "is_cancelled",
                "created_at",
            )

            return build_response(
                message="User plans retrieved successfully",
                status=True,
                status_code=200,
                response=list(user_plans),
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Error getting user plans: {str(e)}")
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# Re-export webhook view
from authapp.stripe_webhooks import StripeWebhookView

__all__ = [
    "CreatePaymentIntentView",
    "ConfirmPaymentView",
    "PaymentIntentStatusView",
    "CancelPaymentView",
    "RefundPaymentView",
    "GetPlansView",
    "UserPlansView",
    "StripeWebhookView",
    "CreateCheckoutSessionView",
    "ConfirmCheckoutSessionView",
]
