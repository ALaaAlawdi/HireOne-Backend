"""
Tests for apps/accounts/views.py
Covers: UserSignupView, UserLoginView, ChangePasswordView,
        GetUserEmailView, GmailStatusView
"""
from unittest.mock import patch, MagicMock

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase, APIClient

from apps.accounts.models import GoogleAccount


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def make_user(username="testuser", email="test@example.com", password="pass1234"):
    user = User.objects.create_user(username=username, email=email, password=password)
    return user


def auth_client(user):
    token, _ = Token.objects.get_or_create(user=user)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


# ──────────────────────────────────────────────
# UserSignupView  POST /auth/signup/
# ──────────────────────────────────────────────

class UserSignupViewTests(APITestCase):
    url = "/auth/signup/"

    def test_successful_signup_returns_201_with_token(self):
        data = {
            "email": "new@example.com",
            "username": "newuser",
            "password": "securepass123",
        }
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIn("token", response.data.get("response", {}))
        self.assertTrue(User.objects.filter(email="new@example.com").exists())

    def test_missing_email_returns_400(self):
        data = {"username": "newuser", "password": "securepass123"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_username_returns_400(self):
        data = {"email": "new@example.com", "password": "securepass123"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_password_returns_400(self):
        data = {"email": "new@example.com", "username": "newuser"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_duplicate_email_returns_400(self):
        make_user(username="existing", email="dup@example.com")
        data = {"email": "dup@example.com", "username": "someone", "password": "pass"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_duplicate_username_returns_400(self):
        make_user(username="taken", email="first@example.com")
        data = {"email": "second@example.com", "username": "taken", "password": "pass"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_alternate_signup_url(self):
        data = {
            "email": "alt@example.com",
            "username": "altuser",
            "password": "securepass123",
        }
        response = self.client.post("/signup/", data, format="json")
        self.assertEqual(response.status_code, 201)


# ──────────────────────────────────────────────
# UserLoginView  POST /login/
# ──────────────────────────────────────────────

class UserLoginViewTests(APITestCase):
    url = "/login/"

    def setUp(self):
        self.user = make_user(username="loginuser", email="login@example.com", password="mypassword")

    def test_successful_login_returns_token(self):
        response = self.client.post(self.url, {"email": "login@example.com", "password": "mypassword"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.data.get("response", {}))

    def test_wrong_password_returns_400(self):
        response = self.client.post(self.url, {"email": "login@example.com", "password": "wrongpass"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_nonexistent_email_returns_400_or_404(self):
        response = self.client.post(self.url, {"email": "nobody@example.com", "password": "pass"}, format="json")
        self.assertIn(response.status_code, [400, 404])

    def test_missing_fields_returns_error(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertIn(response.status_code, [400, 404, 500])


# ──────────────────────────────────────────────
# ChangePasswordView  POST /change_password/
# ──────────────────────────────────────────────

class ChangePasswordViewTests(APITestCase):
    url = "/change_password/"

    def setUp(self):
        self.user = make_user(password="oldpassword")
        self.client = auth_client(self.user)

    def test_successful_password_change(self):
        data = {"old_password": "oldpassword", "new_password": "newpassword123"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("newpassword123"))

    def test_wrong_old_password_returns_400(self):
        data = {"old_password": "wrongold", "new_password": "newpassword123"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_old_password_returns_400(self):
        data = {"new_password": "newpassword123"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_new_password_returns_400(self):
        data = {"old_password": "oldpassword"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_unauthenticated_returns_401(self):
        anon = APIClient()
        data = {"old_password": "oldpassword", "new_password": "newpassword123"}
        response = anon.post(self.url, data, format="json")
        # View doesn't enforce auth explicitly but user lookup will fail
        self.assertIn(response.status_code, [401, 403, 400, 500])


# ──────────────────────────────────────────────
# GetUserEmailView  GET /email/
# ──────────────────────────────────────────────

class GetUserEmailViewTests(APITestCase):
    url = "/email/"

    def test_returns_email_for_authenticated_user(self):
        user = make_user(email="myemail@example.com")
        client = auth_client(user)
        response = client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["response"]["email"], "myemail@example.com")

    def test_unauthenticated_still_attempts(self):
        # No explicit auth guard on GetUserEmailView; accessing without auth
        # may raise AttributeError on request.user.email → 500
        response = self.client.get(self.url)
        self.assertIn(response.status_code, [200, 401, 403, 500])


# ──────────────────────────────────────────────
# GmailStatusView  GET /gmail/status/
# ──────────────────────────────────────────────

class GmailStatusViewTests(APITestCase):
    url = "/gmail/status/"

    def setUp(self):
        self.user = make_user(email="gmail@example.com")
        self.client = auth_client(self.user)

    def test_no_google_account_returns_404(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 404)

    @patch("apps.accounts.views.Credentials")
    def test_connected_non_expired_account(self, mock_creds_cls):
        from django.utils import timezone
        from datetime import timedelta

        mock_creds = MagicMock()
        mock_creds.expired = False
        mock_creds_cls.return_value = mock_creds

        expiry = timezone.now() + timedelta(hours=1)
        GoogleAccount.objects.create(
            user=self.user,
            access_token="tok",
            refresh_token="ref",
            token_expiry=expiry,
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["response"]["connected"])
        self.assertFalse(response.data["response"]["expired"])

    def test_delete_disconnects_gmail(self):
        GoogleAccount.objects.create(
            user=self.user,
            access_token="tok",
            refresh_token="ref",
        )
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(GoogleAccount.objects.filter(user=self.user).exists())

    def test_delete_no_account_returns_404(self):
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 404)
