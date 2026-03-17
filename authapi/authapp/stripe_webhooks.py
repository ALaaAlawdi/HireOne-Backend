from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.http import HttpResponse
import stripe
import json
from django.conf import settings

from apps.payments.services import StripeService
from apps.core.logger import setup_logger

logger = setup_logger(__name__)
stripe.api_key = settings.STRIPE_API_KEY


@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(APIView):
    """
    Handle Stripe webhook events.
    
    Webhook URL: POST /api/webhooks/stripe/
    
    Supported events:
    - payment_intent.succeeded
    - payment_intent.payment_failed
    - payment_intent.canceled
    - customer.subscription.created
    - customer.subscription.updated
    - customer.subscription.deleted
    """

    def post(self, request):
        payload = request.body
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")

        try:
            # Verify webhook signature
            event = stripe.Webhook.construct_event(
                payload,
                sig_header,
                settings.STRIPE_WEBHOOK_SECRET,
            )

        except ValueError as e:
            # Invalid payload
            logger.error(f"Invalid payload: {str(e)}")
            return HttpResponse(status=400)

        except stripe.error.SignatureVerificationError as e:
            # Invalid signature
            logger.error(f"Invalid signature: {str(e)}")
            return HttpResponse(status=400)

        # Handle the event
        try:
            result = StripeService.handle_webhook_event(event)
            
            if result:
                return HttpResponse(status=200)
            else:
                logger.warning(f"Failed to handle webhook event: {event['type']}")
                return HttpResponse(status=400)

        except Exception as e:
            logger.error(f"Error handling webhook: {str(e)}")
            return HttpResponse(status=500)
