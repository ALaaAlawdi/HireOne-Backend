"""
Tests for apps/linkedin/views.py
Covers: UserLinkedInAccountView (GET/PUT),
        ScraperViewToGetLinkedInAccountCredentials,
        ScraperViewToGetUserResume
"""
import base64
from unittest.mock import patch

from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase, APIClient

from apps.linkedin.models import UserLinkedInAccountCredentials
from apps.profiles.models import UserFiles
from apps.core.helpers import safe_b64encode


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def make_user(username="liuser", email="li@example.com", password="pass1234"):
    return User.objects.create_user(username=username, email=email, password=password)


def auth_client(user):
    token, _ = Token.objects.get_or_create(user=user)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


def make_linkedin_account(user, email="user@linkedin.com", password="lipass", authorized=True):
    return UserLinkedInAccountCredentials.objects.create(
        user_id=user,
        linkedin_email=safe_b64encode(email),
        linkedin_password=safe_b64encode(password),
        is_authorized=authorized,
    )


# ──────────────────────────────────────────────
# UserLinkedInAccountView  POST /accounts/
# ──────────────────────────────────────────────

class UserLinkedInAccountViewPostTests(APITestCase):
    url = "/accounts/"

    def setUp(self):
        self.user = make_user()
        self.client = auth_client(self.user)

    @patch("apps.linkedin.views.test_linkedin_credentials", return_value=True)
    def test_saves_credentials_when_valid(self, mock_test):
        data = {"linkedin_email": "me@linkedin.com", "linkedin_password": "mypass"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            UserLinkedInAccountCredentials.objects.filter(user_id=self.user).exists()
        )

    @patch("apps.linkedin.views.test_linkedin_credentials", return_value=False)
    def test_invalid_credentials_returns_500(self, mock_test):
        data = {"linkedin_email": "bad@linkedin.com", "linkedin_password": "wrongpass"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 500)

    def test_missing_email_returns_400(self):
        data = {"linkedin_password": "mypass"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_password_returns_400(self):
        data = {"linkedin_email": "me@linkedin.com"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_unauthenticated_returns_401(self):
        anon = APIClient()
        data = {"linkedin_email": "me@linkedin.com", "linkedin_password": "pass"}
        response = anon.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 401)

    @patch("apps.linkedin.views.test_linkedin_credentials", return_value=True)
    def test_credentials_are_base64_encoded_in_db(self, mock_test):
        data = {"linkedin_email": "me@linkedin.com", "linkedin_password": "secret"}
        self.client.post(self.url, data, format="json")
        account = UserLinkedInAccountCredentials.objects.get(user_id=self.user)
        # Password should be base64-encoded, not plain text
        self.assertNotEqual(account.linkedin_password, "secret")
        decoded = base64.b64decode(account.linkedin_password).decode()
        self.assertEqual(decoded, "secret")


# ──────────────────────────────────────────────
# UserLinkedInAccountView  GET /accounts/
# ──────────────────────────────────────────────

class UserLinkedInAccountViewGetTests(APITestCase):
    url = "/accounts/"

    def setUp(self):
        self.user = make_user(username="ligetuser", email="liget@example.com")
        self.client = auth_client(self.user)

    def test_no_credentials_returns_404(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 404)

    def test_returns_decoded_credentials(self):
        make_linkedin_account(self.user, email="myemail@li.com", password="mypass")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        resp_data = response.data["response"]
        self.assertEqual(resp_data["linkedin_email"], "myemail@li.com")
        self.assertEqual(resp_data["linkedin_password"], "mypass")
        self.assertTrue(resp_data["is_authorized"])

    def test_unauthenticated_returns_401(self):
        anon = APIClient()
        response = anon.get(self.url)
        self.assertEqual(response.status_code, 401)


# ──────────────────────────────────────────────
# UserLinkedInAccountView  PUT /accounts/
# ──────────────────────────────────────────────

class UserLinkedInAccountViewPutTests(APITestCase):
    url = "/accounts/"

    def setUp(self):
        self.user = make_user(username="liputuser", email="liput@example.com")
        self.client = auth_client(self.user)

    def test_disconnect_clears_credentials(self):
        make_linkedin_account(self.user)
        response = self.client.put(self.url, {}, format="json")
        self.assertEqual(response.status_code, 200)
        account = UserLinkedInAccountCredentials.objects.get(user_id=self.user)
        self.assertEqual(account.linkedin_email, "")
        self.assertEqual(account.linkedin_password, "")
        self.assertFalse(account.is_authorized)

    def test_no_account_returns_404(self):
        response = self.client.put(self.url, {}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_returns_401(self):
        anon = APIClient()
        response = anon.put(self.url, {}, format="json")
        self.assertEqual(response.status_code, 401)


# ──────────────────────────────────────────────
# ScraperViewToGetLinkedInAccountCredentials  GET /accounts/get/
# ──────────────────────────────────────────────

class ScraperCredentialsViewTests(APITestCase):
    url = "/accounts/get/"

    def setUp(self):
        self.user = make_user(username="scraperuser", email="scraper@example.com")
        make_linkedin_account(self.user, email="scr@linkedin.com", password="scrpass")

    def test_returns_credentials_for_valid_user(self):
        response = self.client.get(self.url, {"user_id": self.user.id})
        self.assertEqual(response.status_code, 200)

    def test_invalid_user_id_returns_404(self):
        response = self.client.get(self.url, {"user_id": 99999})
        self.assertEqual(response.status_code, 404)

    def test_user_without_credentials_returns_404(self):
        other_user = make_user(username="nocred", email="nocred@example.com")
        response = self.client.get(self.url, {"user_id": other_user.id})
        self.assertEqual(response.status_code, 404)


# ──────────────────────────────────────────────
# ScraperViewToGetUserResume  GET /resume/get/
# ──────────────────────────────────────────────

class ScraperResumeViewTests(APITestCase):
    url = "/resume/get/"

    def setUp(self):
        self.user = make_user(username="resumeuser", email="resume@example.com")

    def test_returns_resume_for_valid_user(self):
        UserFiles.objects.create(
            user_id=self.user,
            resumePath="/media/resume.pdf",
            resumeName="My CV",
        )
        response = self.client.get(self.url, {"user_id": self.user.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["response"]["resume_name"], "My CV")

    def test_user_without_resume_returns_404_or_200_none(self):
        response = self.client.get(self.url, {"user_id": self.user.id})
        # If no file exists, view may return 200 with None or 404
        self.assertIn(response.status_code, [200, 404])

    def test_invalid_user_id_returns_404(self):
        response = self.client.get(self.url, {"user_id": 99999})
        self.assertEqual(response.status_code, 404)
