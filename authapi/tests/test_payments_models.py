"""
Tests for apps/payments/models.py
Covers: StripeCustomer, StripePlan, StripePaymentIntent, StripeWebhookEvent
"""
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from apps.subscriptions.models import Plans, UserPlans, DurationChoices
from apps.payments.models import (
    StripeCustomer,
    StripePlan,
    StripePaymentIntent,
    StripeWebhookEvent,
)


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def make_user(username="payuser", email="pay@example.com"):
    return User.objects.create_user(username=username, email=email, password="pass")


def make_plan():
    return Plans.objects.create(
        name="Basic",
        description="Basic plan",
        price="9.99",
        duration=DurationChoices.MONTHLY,
    )


def make_user_plan(user, plan):
    return UserPlans.objects.create(
        user=user,
        plan=plan,
        end_date=timezone.now() + timedelta(days=30),
    )


# ──────────────────────────────────────────────
# StripeCustomer
# ──────────────────────────────────────────────

class StripeCustomerModelTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_create_stripe_customer(self):
        sc = StripeCustomer.objects.create(
            user=self.user,
            stripe_customer_id="cus_test123",
        )
        self.assertEqual(sc.stripe_customer_id, "cus_test123")

    def test_str_representation(self):
        sc = StripeCustomer.objects.create(
            user=self.user,
            stripe_customer_id="cus_abc",
        )
        self.assertIn(self.user.email, str(sc))
        self.assertIn("cus_abc", str(sc))

    def test_one_to_one_constraint(self):
        from django.db import IntegrityError
        StripeCustomer.objects.create(user=self.user, stripe_customer_id="cus_1")
        with self.assertRaises(IntegrityError):
            StripeCustomer.objects.create(user=self.user, stripe_customer_id="cus_2")

    def test_unique_customer_id(self):
        from django.db import IntegrityError
        user2 = make_user(username="payuser2", email="pay2@example.com")
        StripeCustomer.objects.create(user=self.user, stripe_customer_id="cus_dup")
        with self.assertRaises(IntegrityError):
            StripeCustomer.objects.create(user=user2, stripe_customer_id="cus_dup")

    def test_reverse_relation(self):
        StripeCustomer.objects.create(user=self.user, stripe_customer_id="cus_rev")
        self.assertEqual(self.user.stripe_customer.stripe_customer_id, "cus_rev")

    def test_db_table_name(self):
        self.assertEqual(StripeCustomer._meta.db_table, "authapp_stripecustomer")


# ──────────────────────────────────────────────
# StripePlan
# ──────────────────────────────────────────────

class StripePlanModelTests(TestCase):
    def setUp(self):
        self.plan = make_plan()

    def test_create_stripe_plan(self):
        sp = StripePlan.objects.create(
            plan=self.plan,
            stripe_product_id="prod_test",
            stripe_price_id="price_test",
        )
        self.assertEqual(sp.stripe_product_id, "prod_test")

    def test_str_representation(self):
        sp = StripePlan.objects.create(
            plan=self.plan,
            stripe_product_id="prod_abc",
            stripe_price_id="price_abc",
        )
        self.assertIn("prod_abc", str(sp))

    def test_one_to_one_with_plan(self):
        from django.db import IntegrityError
        StripePlan.objects.create(
            plan=self.plan,
            stripe_product_id="prod_1",
            stripe_price_id="price_1",
        )
        with self.assertRaises(IntegrityError):
            StripePlan.objects.create(
                plan=self.plan,
                stripe_product_id="prod_2",
                stripe_price_id="price_2",
            )

    def test_db_table_name(self):
        self.assertEqual(StripePlan._meta.db_table, "authapp_stripeplan")


# ──────────────────────────────────────────────
# StripePaymentIntent
# ──────────────────────────────────────────────

class StripePaymentIntentModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="intentuser", email="intent@example.com")
        self.plan = make_plan()
        self.user_plan = make_user_plan(self.user, self.plan)

    def test_create_payment_intent(self):
        pi = StripePaymentIntent.objects.create(
            user=self.user,
            user_plan=self.user_plan,
            stripe_payment_intent_id="pi_test123",
            stripe_client_secret="pi_test123_secret",
            amount="99.99",
        )
        self.assertEqual(pi.status, "requires_payment_method")
        self.assertEqual(pi.currency, "USD")

    def test_str_representation(self):
        pi = StripePaymentIntent.objects.create(
            user=self.user,
            stripe_payment_intent_id="pi_abc",
            stripe_client_secret="secret_abc",
            amount="9.99",
        )
        self.assertIn(self.user.email, str(pi))
        self.assertIn("pi_abc", str(pi))

    def test_user_plan_nullable(self):
        pi = StripePaymentIntent.objects.create(
            user=self.user,
            user_plan=None,
            stripe_payment_intent_id="pi_noplan",
            stripe_client_secret="sec",
            amount="5.00",
        )
        self.assertIsNone(pi.user_plan)

    def test_unique_payment_intent_id(self):
        from django.db import IntegrityError
        StripePaymentIntent.objects.create(
            user=self.user,
            stripe_payment_intent_id="pi_dup",
            stripe_client_secret="sec1",
            amount="5.00",
        )
        user2 = make_user(username="u2", email="u2@example.com")
        with self.assertRaises(IntegrityError):
            StripePaymentIntent.objects.create(
                user=user2,
                stripe_payment_intent_id="pi_dup",
                stripe_client_secret="sec2",
                amount="5.00",
            )

    def test_reverse_relation_stripe_payments(self):
        StripePaymentIntent.objects.create(
            user=self.user,
            stripe_payment_intent_id="pi_rel",
            stripe_client_secret="sec",
            amount="9.99",
        )
        self.assertEqual(self.user.stripe_payments.count(), 1)

    def test_db_table_name(self):
        self.assertEqual(StripePaymentIntent._meta.db_table, "authapp_stripepaymentintent")


# ──────────────────────────────────────────────
# StripeWebhookEvent
# ──────────────────────────────────────────────

class StripeWebhookEventModelTests(TestCase):
    def test_create_webhook_event(self):
        event = StripeWebhookEvent.objects.create(
            stripe_event_id="evt_test123",
            event_type="payment_intent.succeeded",
            payload={"data": "value"},
        )
        self.assertFalse(event.processed)
        self.assertEqual(event.event_type, "payment_intent.succeeded")

    def test_str_representation(self):
        event = StripeWebhookEvent.objects.create(
            stripe_event_id="evt_abc",
            event_type="payment_intent.created",
            payload={},
        )
        self.assertIn("evt_abc", str(event))

    def test_mark_processed(self):
        event = StripeWebhookEvent.objects.create(
            stripe_event_id="evt_proc",
            event_type="charge.succeeded",
            payload={},
        )
        event.processed = True
        event.save()
        event.refresh_from_db()
        self.assertTrue(event.processed)

    def test_unique_event_id(self):
        from django.db import IntegrityError
        StripeWebhookEvent.objects.create(
            stripe_event_id="evt_dup",
            event_type="charge.succeeded",
            payload={},
        )
        with self.assertRaises(IntegrityError):
            StripeWebhookEvent.objects.create(
                stripe_event_id="evt_dup",
                event_type="charge.failed",
                payload={},
            )

    def test_db_table_name(self):
        self.assertEqual(StripeWebhookEvent._meta.db_table, "authapp_stripewebhookevent")
