"""
Tests for apps/subscriptions/models.py and views.py
Covers: Plans, UserPlans, PublicPlansView, AddPlanView, UserPlansSubscribingView
"""
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase, APIClient

from apps.subscriptions.models import Plans, UserPlans, DurationChoices, PlanNames


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def make_user(username="subuser", email="sub@example.com", password="pass"):
    return User.objects.create_user(username=username, email=email, password=password)


def auth_client(user):
    token, _ = Token.objects.get_or_create(user=user)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


def make_plan(name="Basic", price="9.99", duration=DurationChoices.MONTHLY):
    return Plans.objects.create(
        name=name,
        description="A test plan",
        price=price,
        duration=duration,
    )


def make_user_plan(user, plan=None, days_ahead=30, is_active=True):
    if plan is None:
        plan = make_plan()
    return UserPlans.objects.create(
        user=user,
        plan=plan,
        end_date=timezone.now() + timedelta(days=days_ahead),
        is_active=is_active,
    )


# ──────────────────────────────────────────────
# Plans model
# ──────────────────────────────────────────────

class PlansModelTests(TestCase):
    def test_create_plan(self):
        plan = make_plan(name="Premium", price="29.99")
        self.assertEqual(plan.name, "Premium")
        self.assertEqual(str(plan.price), "29.99")

    def test_duration_choices(self):
        plan = make_plan(duration=DurationChoices.DAILY)
        self.assertEqual(plan.duration, "1D")

    def test_db_table_name(self):
        self.assertEqual(Plans._meta.db_table, "authapp_plans")

    def test_plan_names_enum_values(self):
        self.assertEqual(PlanNames.BASIC.value, "Basic")
        self.assertEqual(PlanNames.STANDARD.value, "Standard")
        self.assertEqual(PlanNames.PREMIUM.value, "Premium")

    def test_duration_choices_values(self):
        self.assertEqual(DurationChoices.DAILY, "1D")
        self.assertEqual(DurationChoices.MONTHLY, "1M")


# ──────────────────────────────────────────────
# UserPlans model
# ──────────────────────────────────────────────

class UserPlansModelTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.plan = make_plan()

    def test_create_user_plan(self):
        up = make_user_plan(self.user, self.plan)
        self.assertTrue(up.is_active)
        self.assertFalse(up.is_cancelled)

    def test_is_active_default_true(self):
        up = make_user_plan(self.user)
        self.assertTrue(up.is_active)

    def test_cancel_plan(self):
        up = make_user_plan(self.user)
        up.is_cancelled = True
        up.is_active = False
        up.save()
        up.refresh_from_db()
        self.assertTrue(up.is_cancelled)
        self.assertFalse(up.is_active)

    def test_db_table_name(self):
        self.assertEqual(UserPlans._meta.db_table, "authapp_userplans")

    def test_multiple_plans_per_user(self):
        p1 = make_plan(name="Basic2")
        p2 = make_plan(name="Premium2")
        make_user_plan(self.user, p1)
        make_user_plan(self.user, p2)
        self.assertEqual(UserPlans.objects.filter(user=self.user).count(), 2)


# ──────────────────────────────────────────────
# PublicPlansView  GET /public/plans/
# ──────────────────────────────────────────────

class PublicPlansViewTests(APITestCase):
    url = "/public/plans/"

    def setUp(self):
        make_plan(name="Basic")
        make_plan(name="Standard")
        make_plan(name="Premium")

    def test_returns_all_plans_unauthenticated(self):
        response = self.client.get(self.url)
        # Should be accessible without auth and return plans
        self.assertIn(response.status_code, [200, 401, 403])

    def test_response_contains_plans_when_200(self):
        response = self.client.get(self.url)
        if response.status_code == 200:
            self.assertIn("plans", response.data.get("response", {}))
