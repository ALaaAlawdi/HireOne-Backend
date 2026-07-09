import stripe
from django.conf import settings
from django.contrib.auth.models import User
from decimal import Decimal
from .models import StripeCustomer, StripePlan, StripePaymentIntent, StripeWebhookEvent
from apps.subscriptions.models import Plans, UserPlans
from apps.core.logger import setup_logger

logger = setup_logger(__name__)

# Configure Stripe API
stripe.api_key = settings.STRIPE_API_KEY


class StripeService:
    """Handle all Stripe payment operations"""

    @staticmethod
    def create_or_get_customer(user: User) -> str:
        """Create or get Stripe customer ID for a user"""
        try:
            stripe_customer = StripeCustomer.objects.get(user=user)
            return stripe_customer.stripe_customer_id
        except StripeCustomer.DoesNotExist:
            try:
                customer = stripe.Customer.create(
                    email=user.email,
                    name=f"{user.first_name} {user.last_name}",
                    metadata={"user_id": user.id},
                )
                StripeCustomer.objects.create(
                    user=user,
                    stripe_customer_id=customer.id,
                )
                logger.info(f"Created Stripe customer for user {user.email}: {customer.id}")
                return customer.id
            except stripe.error.StripeError as e:
                logger.error(f"Error creating Stripe customer: {str(e)}")
                raise

    @staticmethod
    def create_payment_intent(
        user: User,
        plan_id: int,
        amount: Decimal,
        currency: str = "USD",
    ) -> tuple:
        """Create a Stripe payment intent for a user"""
        try:
            stripe_customer_id = StripeService.create_or_get_customer(user)
            amount_cents = int(amount * 100)
            payment_intent = stripe.PaymentIntent.create(
                amount=amount_cents,
                currency=currency.lower(),
                customer=stripe_customer_id,
                metadata={
                    "user_id": user.id,
                    "plan_id": plan_id,
                    "user_email": user.email,
                },
            )
            from django.utils import timezone
            from datetime import timedelta

            plan = Plans.objects.get(id=plan_id)

            if plan.duration == "1D":
                end_date = timezone.now() + timedelta(days=1)
            else:
                end_date = timezone.now() + timedelta(days=30)

            user_plan = UserPlans.objects.create(
                user=user,
                plan=plan,
                end_date=end_date,
                is_active=False,
            )
            stripe_payment = StripePaymentIntent.objects.create(
                user=user,
                user_plan=user_plan,
                stripe_payment_intent_id=payment_intent.id,
                stripe_client_secret=payment_intent.client_secret,
                amount=amount,
                currency=currency,
                status=payment_intent.status,
            )
            logger.info(f"Created payment intent for user {user.email}: {payment_intent.id}")
            return {
                "client_secret": payment_intent.client_secret,
                "payment_intent_id": payment_intent.id,
                "public_key": settings.STRIPE_PUBLISHABLE_KEY,
                "amount": float(amount),
                "currency": currency,
            }, stripe_payment
        except stripe.error.StripeError as e:
            logger.error(f"Error creating payment intent: {str(e)}")
            raise
        except Plans.DoesNotExist:
            logger.error(f"Plan with ID {plan_id} not found")
            raise

    @staticmethod
    def confirm_payment_intent(payment_intent_id: str) -> bool:
        """Confirm a payment intent has succeeded"""
        try:
            from django.utils import timezone
            from datetime import timedelta

            payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)
            if payment_intent.status == "succeeded":
                stripe_payment = StripePaymentIntent.objects.get(
                    stripe_payment_intent_id=payment_intent_id
                )
                stripe_payment.status = "succeeded"
                stripe_payment.save()

                # Activate the associated user plan
                if stripe_payment.user_plan:
                    user_plan = stripe_payment.user_plan
                    user_plan.is_active = True
                    user_plan.start_date = timezone.now()
                    if user_plan.plan.duration == "1D":
                        user_plan.end_date = timezone.now() + timedelta(days=1)
                    elif user_plan.plan.duration == "1M":
                        user_plan.end_date = timezone.now() + timedelta(days=30)
                    else:
                        user_plan.end_date = timezone.now() + timedelta(days=30)
                    user_plan.save()
                    logger.info(f"User plan activated for payment {payment_intent_id}")

                logger.info(f"Payment confirmed: {payment_intent_id}")
                return True
            else:
                logger.warning(f"Payment intent status: {payment_intent.status}")
                return False
        except stripe.error.StripeError as e:
            logger.error(f"Error confirming payment: {str(e)}")
            raise

    @staticmethod
    def cancel_payment_intent(payment_intent_id: str) -> bool:
        """Cancel a payment intent"""
        try:
            stripe.PaymentIntent.cancel(payment_intent_id)
            stripe_payment = StripePaymentIntent.objects.get(
                stripe_payment_intent_id=payment_intent_id
            )
            stripe_payment.status = "canceled"
            stripe_payment.save()
            logger.info(f"Payment intent canceled: {payment_intent_id}")
            return True
        except stripe.error.StripeError as e:
            logger.error(f"Error canceling payment: {str(e)}")
            raise

    @staticmethod
    def retrieve_payment_intent(payment_intent_id: str):
        """Retrieve payment intent details from Stripe"""
        try:
            return stripe.PaymentIntent.retrieve(payment_intent_id)
        except stripe.error.StripeError as e:
            logger.error(f"Error retrieving payment intent: {str(e)}")
            raise

    @staticmethod
    def create_stripe_product(plan: Plans) -> tuple:
        """Create a Stripe product and price for a plan"""
        try:
            product = stripe.Product.create(
                name=plan.name,
                description=plan.description,
                metadata={"plan_id": plan.id},
            )
            price = stripe.Price.create(
                product=product.id,
                amount=int(plan.price * 100),
                currency=settings.STRIPE_CURRENCY.lower(),
                recurring={"interval": "month", "interval_count": 1},
                metadata={"plan_id": plan.id},
            )
            StripePlan.objects.create(
                plan=plan,
                stripe_product_id=product.id,
                stripe_price_id=price.id,
            )
            logger.info(f"Created Stripe product and price for plan {plan.name}")
            return product.id, price.id
        except stripe.error.StripeError as e:
            logger.error(f"Error creating Stripe product: {str(e)}")
            raise

    @staticmethod
    def update_stripe_product(plan: Plans) -> tuple:
        """Update Stripe product and price for a plan"""
        try:
            stripe_plan = StripePlan.objects.get(plan=plan)
            stripe.Product.modify(
                stripe_plan.stripe_product_id,
                name=plan.name,
                description=plan.description,
            )
            new_price = stripe.Price.create(
                product=stripe_plan.stripe_product_id,
                amount=int(plan.price * 100),
                currency=settings.STRIPE_CURRENCY.lower(),
                recurring={"interval": "month", "interval_count": 1},
            )
            stripe_plan.stripe_price_id = new_price.id
            stripe_plan.save()
            logger.info(f"Updated Stripe product for plan {plan.name}")
            return stripe_plan.stripe_product_id, new_price.id
        except StripePlan.DoesNotExist:
            logger.warning(f"StripePlan not found for plan {plan.id}, creating new one")
            return StripeService.create_stripe_product(plan)
        except stripe.error.StripeError as e:
            logger.error(f"Error updating Stripe product: {str(e)}")
            raise

    @staticmethod
    def refund_payment(payment_intent_id: str) -> bool:
        """Refund a successful payment"""
        try:
            payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)
            if payment_intent.charges.data:
                charge_id = payment_intent.charges.data[0].id
                refund = stripe.Refund.create(charge=charge_id)
                logger.info(f"Refund created: {refund.id}")
                return True
            else:
                logger.warning(f"No charges found for payment intent {payment_intent_id}")
                return False
        except stripe.error.StripeError as e:
            logger.error(f"Error refunding payment: {str(e)}")
            raise

    @staticmethod
    def create_checkout_session(user: User, plan_id: int, success_url: str, cancel_url: str):
        """Create a Stripe Checkout Session (hosted payment page)"""
        try:
            stripe_customer_id = StripeService.create_or_get_customer(user)
            plan = Plans.objects.get(id=plan_id)
            amount_cents = int(plan.price * 100)
            session = stripe.checkout.Session.create(
                customer=stripe_customer_id,
                payment_method_types=["card"],
                line_items=[{
                    "price_data": {
                        "currency": settings.STRIPE_CURRENCY.lower(),
                        "product_data": {
                            "name": plan.name,
                            "description": plan.description or plan.name,
                        },
                        "unit_amount": amount_cents,
                    },
                    "quantity": 1,
                }],
                mode="payment",
                success_url=success_url,
                cancel_url=cancel_url,
                metadata={
                    "user_id": str(user.id),
                    "plan_id": str(plan_id),
                    "user_email": user.email,
                },
            )
            logger.info(f"Created checkout session for user {user.email}: {session.id}")
            return session
        except stripe.error.StripeError as e:
            logger.error(f"Error creating checkout session: {str(e)}")
            raise
        except Plans.DoesNotExist:
            logger.error(f"Plan with ID {plan_id} not found")
            raise

    @staticmethod
    def confirm_checkout_session(session_id: str, user: User):
        """Confirm a checkout session and activate the user's plan"""
        try:
            from django.utils import timezone
            from datetime import timedelta

            session = stripe.checkout.Session.retrieve(session_id)
            if session.payment_status != "paid":
                return False, "Payment not completed"

            plan_id = int(session.metadata.get("plan_id"))
            plan = Plans.objects.get(id=plan_id)

            if plan.duration == "1D":
                end_date = timezone.now() + timedelta(days=1)
            else:
                end_date = timezone.now() + timedelta(days=30)

            existing = UserPlans.objects.filter(user=user, plan=plan)
            if existing.exists():
                existing.update(
                    is_active=True,
                    start_date=timezone.now(),
                    end_date=end_date,
                    is_cancelled=False,
                )
                user_plan = existing.first()
            else:
                user_plan = UserPlans.objects.create(
                    user=user,
                    plan=plan,
                    is_active=True,
                    start_date=timezone.now(),
                    end_date=end_date,
                )
            logger.info(f"Checkout confirmed for user {user.email}, plan {plan.name}")
            return True, user_plan
        except stripe.error.StripeError as e:
            logger.error(f"Error confirming checkout session: {str(e)}")
            raise

    @staticmethod
    def handle_webhook_event(event_data: dict) -> bool:
        """Handle incoming Stripe webhook events"""
        try:
            event_id = event_data.get("id")
            event_type = event_data.get("type")
            if StripeWebhookEvent.objects.filter(stripe_event_id=event_id).exists():
                logger.warning(f"Webhook event {event_id} already processed")
                return True
            webhook_event = StripeWebhookEvent.objects.create(
                stripe_event_id=event_id,
                event_type=event_type,
                payload=event_data,
            )
            if event_type == "payment_intent.succeeded":
                StripeService._handle_payment_succeeded(event_data)
            elif event_type == "payment_intent.payment_failed":
                StripeService._handle_payment_failed(event_data)
            elif event_type == "customer.subscription.updated":
                StripeService._handle_subscription_updated(event_data)
            elif event_type == "customer.subscription.deleted":
                StripeService._handle_subscription_deleted(event_data)
            webhook_event.processed = True
            webhook_event.save()
            logger.info(f"Processed webhook event: {event_type}")
            return True
        except Exception as e:
            logger.error(f"Error handling webhook event: {str(e)}")
            return False

    @staticmethod
    def _handle_payment_succeeded(event_data: dict):
        """Handle successful payment"""
        try:
            payment_intent_id = event_data["data"]["object"]["id"]
            stripe_payment = StripePaymentIntent.objects.get(
                stripe_payment_intent_id=payment_intent_id
            )
            stripe_payment.status = "succeeded"
            stripe_payment.save()
            if stripe_payment.user_plan:
                from django.utils import timezone
                from datetime import timedelta
                user_plan = stripe_payment.user_plan
                user_plan.is_active = True
                user_plan.start_date = timezone.now()
                if user_plan.plan.duration == "1D":
                    user_plan.end_date = timezone.now() + timedelta(days=1)
                elif user_plan.plan.duration == "1M":
                    user_plan.end_date = timezone.now() + timedelta(days=30)
                user_plan.save()
                logger.info(f"User plan activated for user {stripe_payment.user.email}")
        except StripePaymentIntent.DoesNotExist:
            logger.error(f"StripePaymentIntent {payment_intent_id} not found")

    @staticmethod
    def _handle_payment_failed(event_data: dict):
        """Handle failed payment"""
        try:
            payment_intent_id = event_data["data"]["object"]["id"]
            stripe_payment = StripePaymentIntent.objects.get(
                stripe_payment_intent_id=payment_intent_id
            )
            stripe_payment.status = "requires_payment_method"
            stripe_payment.save()
            logger.warning(f"Payment failed for user {stripe_payment.user.email}")
        except StripePaymentIntent.DoesNotExist:
            logger.error(f"StripePaymentIntent {payment_intent_id} not found")

    @staticmethod
    def _handle_subscription_updated(event_data: dict):
        logger.info("Subscription updated event received")

    @staticmethod
    def _handle_subscription_deleted(event_data: dict):
        logger.info("Subscription deleted event received")
