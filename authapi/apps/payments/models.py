from django.db import models
from django.contrib.auth.models import User


class StripeCustomer(models.Model):
    """Store Stripe customer IDs for users"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="stripe_customer")
    stripe_customer_id = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'authapp_stripecustomer'

    def __str__(self):
        return f"{self.user.email} → {self.stripe_customer_id}"


class StripePlan(models.Model):
    """Connect Plans to Stripe Product and Price IDs"""
    plan = models.OneToOneField(
        'subscriptions.Plans', on_delete=models.CASCADE, related_name="stripe_plan"
    )
    stripe_product_id = models.CharField(max_length=255)
    stripe_price_id = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'authapp_stripeplan'

    def __str__(self):
        return f"{self.plan.name} → {self.stripe_product_id}"


class StripePaymentIntent(models.Model):
    """Track Stripe payment intents"""
    STATUS_CHOICES = (
        ('requires_payment_method', 'Requires Payment Method'),
        ('requires_confirmation', 'Requires Confirmation'),
        ('requires_action', 'Requires Action'),
        ('processing', 'Processing'),
        ('requires_capture', 'Requires Capture'),
        ('canceled', 'Canceled'),
        ('succeeded', 'Succeeded'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="stripe_payments")
    user_plan = models.ForeignKey(
        'subscriptions.UserPlans', on_delete=models.SET_NULL, null=True, blank=True
    )
    stripe_payment_intent_id = models.CharField(max_length=255, unique=True)
    stripe_client_secret = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='USD')
    status = models.CharField(
        max_length=50, choices=STATUS_CHOICES, default='requires_payment_method'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'authapp_stripepaymentintent'

    def __str__(self):
        return f"{self.user.email} - {self.stripe_payment_intent_id} ({self.status})"


class StripeWebhookEvent(models.Model):
    """Store Stripe webhook events for debugging"""
    stripe_event_id = models.CharField(max_length=255, unique=True)
    event_type = models.CharField(max_length=100)
    payload = models.JSONField()
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'authapp_stripewebhookevent'

    def __str__(self):
        return f"{self.event_type} - {self.stripe_event_id}"
