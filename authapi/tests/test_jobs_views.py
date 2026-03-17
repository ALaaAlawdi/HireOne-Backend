"""
Tests for apps/jobs/views.py
Covers: UserJobsView (POST/GET/PUT), GetUSerJobsForWebView, JobsLogs
"""
from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase, APIClient

from apps.jobs.models import UserJobs, JobStatus, AdditionalData
from apps.linkedin.models import UserLinkedInAccountCredentials


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def make_user(username="jobuser", email="job@example.com", password="pass1234"):
    return User.objects.create_user(username=username, email=email, password=password)


def auth_client(user):
    token, _ = Token.objects.get_or_create(user=user)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


JOB_PAYLOAD_TEMPLATE = {
    "job_title": "Software Engineer",
    "company_name": "Acme Corp",
    "company_url": "https://acme.com",
    "location": "Remote",
    "job_url": "https://jobs.acme.com/1",
    "work_type": "Full-time",
    "posted_at": "2024-01-01",
    "salary": "100k",
    "description": "A great job",
    "is_easy_apply": True,
    "apply_url": "https://apply.acme.com/1",
}


def make_job(user, **overrides):
    """Create a UserJobs record directly."""
    fields = {
        "user_id": user,
        "job_title": "Developer",
        "company_name": "Corp",
        "company_url": "https://corp.com",
        "location": "Remote",
        "job_url": "https://corp.com/job/1",
        "work_type": "Full-time",
        "posted_at": "2024-01-01",
        "salary": "80k",
        "description": "Job desc",
        "is_easy_apply": True,
        "apply_url": "https://apply.corp.com/1",
        "status": JobStatus.NOT_APPLIED,
    }
    fields.update(overrides)
    return UserJobs.objects.create(**fields)


# ──────────────────────────────────────────────
# UserJobsView  POST /jobs/
# ──────────────────────────────────────────────

class UserJobsViewPostTests(APITestCase):
    url = "/jobs/"

    def setUp(self):
        self.user = make_user()

    def _payload(self, **overrides):
        p = {**JOB_PAYLOAD_TEMPLATE, "user_id": self.user.id}
        p.update(overrides)
        return p

    def test_creates_job_returns_201(self):
        response = self.client.post(self.url, [self._payload()], format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(UserJobs.objects.filter(user_id=self.user).count(), 1)

    def test_easy_apply_true_sets_in_progress_status(self):
        self.client.post(self.url, [self._payload(is_easy_apply=True)], format="json")
        job = UserJobs.objects.get(user_id=self.user)
        self.assertEqual(job.status, JobStatus.IN_PROGRESS)

    def test_easy_apply_false_sets_direct_apply_status(self):
        self.client.post(self.url, [self._payload(is_easy_apply=False)], format="json")
        job = UserJobs.objects.get(user_id=self.user)
        self.assertEqual(job.status, JobStatus.DIRECT_APPLY)

    def test_missing_job_title_returns_400(self):
        response = self.client.post(self.url, [self._payload(job_title="")], format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_company_name_returns_400(self):
        response = self.client.post(self.url, [self._payload(company_name="")], format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_location_returns_400(self):
        response = self.client.post(self.url, [self._payload(location="")], format="json")
        self.assertEqual(response.status_code, 400)

    def test_not_a_list_returns_400(self):
        response = self.client.post(self.url, self._payload(), format="json")
        self.assertEqual(response.status_code, 400)

    def test_invalid_user_id_returns_404(self):
        payload = self._payload(user_id=99999)
        response = self.client.post(self.url, [payload], format="json")
        self.assertEqual(response.status_code, 404)

    def test_saves_multiple_jobs(self):
        p1 = self._payload(job_title="Job A")
        p2 = self._payload(job_title="Job B")
        response = self.client.post(self.url, [p1, p2], format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(UserJobs.objects.filter(user_id=self.user).count(), 2)


# ──────────────────────────────────────────────
# UserJobsView  GET /jobs/
# ──────────────────────────────────────────────

class UserJobsViewGetTests(APITestCase):
    url = "/jobs/"

    def setUp(self):
        self.user = make_user()
        make_job(self.user, job_title="Job 1")
        make_job(self.user, job_title="Job 2")

    def test_returns_jobs_for_valid_user(self):
        response = self.client.get(self.url, {"user_id": self.user.id})
        self.assertEqual(response.status_code, 200)
        jobs = response.data["response"]["jobs"]
        self.assertEqual(len(jobs), 2)

    def test_invalid_user_id_returns_404(self):
        response = self.client.get(self.url, {"user_id": 99999})
        self.assertEqual(response.status_code, 404)


# ──────────────────────────────────────────────
# UserJobsView  PUT /jobs/
# ──────────────────────────────────────────────

class UserJobsViewPutTests(APITestCase):
    url = "/jobs/"

    def setUp(self):
        self.user = make_user()
        self.job = make_job(self.user)

    def test_updates_job_status(self):
        data = {"job_id": self.job.id, "status": JobStatus.APPLIED, "user_id": self.user.id}
        response = self.client.put(self.url, data, format="json")
        self.assertEqual(response.status_code, 200)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, JobStatus.APPLIED)

    def test_missing_job_id_returns_400(self):
        data = {"status": JobStatus.APPLIED, "user_id": self.user.id}
        response = self.client.put(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_status_returns_400(self):
        data = {"job_id": self.job.id, "user_id": self.user.id}
        response = self.client.put(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)

    def test_missing_user_id_returns_404(self):
        data = {"job_id": self.job.id, "status": JobStatus.APPLIED}
        response = self.client.put(self.url, data, format="json")
        self.assertEqual(response.status_code, 404)

    def test_wrong_job_id_returns_404(self):
        data = {"job_id": 99999, "status": JobStatus.APPLIED, "user_id": self.user.id}
        response = self.client.put(self.url, data, format="json")
        self.assertEqual(response.status_code, 404)


# ──────────────────────────────────────────────
# GetUSerJobsForWebView  GET /jobs_for_web/
# ──────────────────────────────────────────────

class GetUserJobsForWebViewTests(APITestCase):
    url = "/jobs_for_web/"

    def setUp(self):
        self.user = make_user(username="webuser", email="web@example.com")
        self.client = auth_client(self.user)
        make_job(self.user, is_easy_apply=True)
        make_job(self.user, is_easy_apply=True)
        make_job(self.user, is_easy_apply=False)

    def test_filters_easy_apply_true(self):
        response = self.client.get(self.url, {"is_easy_apply": "true"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["response"]["total_jobs"], 2)

    def test_filters_easy_apply_false(self):
        response = self.client.get(self.url, {"is_easy_apply": "false"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["response"]["total_jobs"], 1)

    def test_missing_param_returns_400(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)

    def test_pagination_defaults(self):
        response = self.client.get(self.url, {"is_easy_apply": "true"})
        self.assertIn("page", response.data["response"])
        self.assertIn("total_pages", response.data["response"])
        self.assertIn("has_next", response.data["response"])

    def test_unauthenticated_returns_401(self):
        anon = APIClient()
        response = anon.get(self.url, {"is_easy_apply": "true"})
        self.assertEqual(response.status_code, 401)


# ──────────────────────────────────────────────
# JobsLogs  POST /jobs/logs/
# ──────────────────────────────────────────────

class JobsLogsTests(APITestCase):
    url = "/jobs/logs/"

    def setUp(self):
        self.user = make_user(username="loguser", email="log@example.com")
        self.client = auth_client(self.user)
        self.job = make_job(self.user)

    def test_missing_job_id_returns_400(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_no_logs_returns_200_with_empty_message(self):
        response = self.client.post(self.url, {"job_id": self.job.id}, format="json")
        self.assertEqual(response.status_code, 200)

    def test_returns_logs_when_present(self):
        AdditionalData.objects.create(
            user_id=self.user,
            job=self.job,
            data_and_label={"label1": "value1"},
        )
        response = self.client.post(self.url, {"job_id": self.job.id}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["status"])

    def test_unauthenticated_returns_401(self):
        anon = APIClient()
        response = anon.post(self.url, {"job_id": self.job.id}, format="json")
        self.assertEqual(response.status_code, 401)
