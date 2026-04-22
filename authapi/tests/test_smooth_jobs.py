"""
Tests for authapp/smooth_jobs.py

_apply_to_job is always mocked — no real Smooth.sh API calls are made.
"""

from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from apps.jobs.models import UserJobs, JobStatus
from apps.linkedin.models import SmoothAccount
from apps.profiles.models import UserFiles
from authapp.smooth_jobs import (
    DAILY_APPLY_LIMIT,
    _applied_today_count,
    _get_external_jobs,
    _get_resume_path,
    apply_external_jobs_for_user,
)


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def make_user(username="smoothuser", email="smooth@example.com"):
    return User.objects.create_user(username=username, email=email, password="pass1234")


def make_external_job(user, status=JobStatus.IN_PROGRESS, **overrides):
    uid = overrides.pop("uid", 1)
    fields = {
        "user_id": user,
        "job_title": f"Engineer {uid}",
        "company_name": "Corp",
        "company_url": "https://corp.com",
        "location": "Remote",
        "job_url": f"https://corp.com/job/{uid}",
        "work_type": "Full-time",
        "posted_at": "2024-01-01",
        "salary": "100k",
        "description": "desc",
        "is_easy_apply": False,
        "apply_url": f"https://apply.corp.com/{uid}",
        "status": status,
    }
    fields.update(overrides)
    return UserJobs.objects.create(**fields)


def make_smooth_account(user, api_key="test-api-key-123"):
    return SmoothAccount.objects.create(user=user, smooth_api_key=api_key)


def make_resume(user, path="resumes/cv.pdf"):
    return UserFiles.objects.create(user_id=user, resumePath=path, resumeName="cv.pdf")


# ──────────────────────────────────────────────
# _applied_today_count
# ──────────────────────────────────────────────

class TestAppliedTodayCount(TestCase):

    def setUp(self):
        self.user = make_user()

    def test_counts_applied_external_jobs_today(self):
        make_external_job(self.user, status=JobStatus.APPLIED)
        self.assertEqual(_applied_today_count(self.user), 1)

    def test_counts_multiple_applied_jobs(self):
        make_external_job(self.user, status=JobStatus.APPLIED, uid=1)
        make_external_job(self.user, status=JobStatus.APPLIED, uid=2)
        self.assertEqual(_applied_today_count(self.user), 2)

    def test_ignores_easy_apply_jobs(self):
        UserJobs.objects.create(
            user_id=self.user,
            job_title="Easy Job",
            company_name="Corp",
            company_url="https://corp.com",
            location="Remote",
            job_url="https://corp.com/easy/1",
            work_type="Full-time",
            posted_at="2024-01-01",
            salary="100k",
            description="desc",
            is_easy_apply=True,
            apply_url="https://apply.corp.com/easy/1",
            status=JobStatus.APPLIED,
        )
        self.assertEqual(_applied_today_count(self.user), 0)

    def test_ignores_non_applied_statuses(self):
        make_external_job(self.user, status=JobStatus.IN_PROGRESS, uid=1)
        make_external_job(self.user, status=JobStatus.Retry_Scheduled, uid=2)
        make_external_job(self.user, status=JobStatus.NOT_APPLIED, uid=3)
        self.assertEqual(_applied_today_count(self.user), 0)

    def test_ignores_applied_jobs_from_previous_days(self):
        job = make_external_job(self.user, status=JobStatus.APPLIED)
        two_days_ago = timezone.now() - timedelta(days=2)
        UserJobs.objects.filter(pk=job.pk).update(updated_at=two_days_ago)
        self.assertEqual(_applied_today_count(self.user), 0)

    def test_does_not_count_other_users_jobs(self):
        other = make_user(username="other", email="other@example.com")
        make_external_job(other, status=JobStatus.APPLIED)
        self.assertEqual(_applied_today_count(self.user), 0)


# ──────────────────────────────────────────────
# _get_external_jobs
# ──────────────────────────────────────────────

class TestGetExternalJobs(TestCase):

    def setUp(self):
        self.user = make_user()

    def test_returns_pending_in_progress_jobs(self):
        make_external_job(self.user, status=JobStatus.IN_PROGRESS)
        jobs = _get_external_jobs(self.user, limit=10)
        self.assertEqual(len(jobs), 1)

    def test_returns_retry_scheduled_jobs(self):
        make_external_job(self.user, status=JobStatus.Retry_Scheduled)
        jobs = _get_external_jobs(self.user, limit=10)
        self.assertEqual(len(jobs), 1)

    def test_excludes_applied_jobs(self):
        make_external_job(self.user, status=JobStatus.APPLIED)
        jobs = _get_external_jobs(self.user, limit=10)
        self.assertEqual(len(jobs), 0)

    def test_excludes_easy_apply_jobs(self):
        UserJobs.objects.create(
            user_id=self.user,
            job_title="Easy Job",
            company_name="Corp",
            company_url="https://corp.com",
            location="Remote",
            job_url="https://corp.com/easy/1",
            work_type="Full-time",
            posted_at="2024-01-01",
            salary="100k",
            description="desc",
            is_easy_apply=True,
            apply_url="https://apply.corp.com/easy/1",
            status=JobStatus.IN_PROGRESS,
        )
        jobs = _get_external_jobs(self.user, limit=10)
        self.assertEqual(len(jobs), 0)

    def test_respects_limit(self):
        for i in range(5):
            make_external_job(self.user, uid=i)
        jobs = _get_external_jobs(self.user, limit=3)
        self.assertEqual(len(jobs), 3)

    def test_returns_empty_when_no_jobs(self):
        jobs = _get_external_jobs(self.user, limit=10)
        self.assertEqual(jobs, [])

    def test_does_not_return_other_users_jobs(self):
        other = make_user(username="other2", email="other2@example.com")
        make_external_job(other)
        jobs = _get_external_jobs(self.user, limit=10)
        self.assertEqual(len(jobs), 0)


# ──────────────────────────────────────────────
# _get_resume_path
# ──────────────────────────────────────────────

class TestGetResumePath(TestCase):

    def setUp(self):
        self.user = make_user()

    def test_raises_if_no_resume_on_file(self):
        with self.assertRaises(FileNotFoundError):
            _get_resume_path(self.user)

    def test_returns_path_when_resume_exists(self):
        make_resume(self.user, path="resumes/my_cv.pdf")
        result = _get_resume_path(self.user)
        self.assertIsInstance(result, Path)
        self.assertTrue(str(result).endswith("my_cv.pdf"))


# ──────────────────────────────────────────────
# apply_external_jobs_for_user
# ──────────────────────────────────────────────

class TestApplyExternalJobsForUser(TestCase):

    def setUp(self):
        self.user = make_user()
        make_resume(self.user)

    def test_raises_if_no_smooth_account(self):
        with self.assertRaises(RuntimeError):
            apply_external_jobs_for_user(self.user)

    def test_raises_if_smooth_account_has_empty_api_key(self):
        SmoothAccount.objects.create(user=self.user, smooth_api_key="")
        with self.assertRaises(RuntimeError):
            apply_external_jobs_for_user(self.user)

    def test_returns_empty_list_if_no_pending_jobs(self):
        make_smooth_account(self.user)
        result = apply_external_jobs_for_user(self.user)
        self.assertEqual(result, [])

    def test_returns_empty_list_if_daily_limit_already_reached(self):
        make_smooth_account(self.user)
        for i in range(DAILY_APPLY_LIMIT):
            make_external_job(self.user, status=JobStatus.APPLIED, uid=i)
        make_external_job(self.user, status=JobStatus.IN_PROGRESS, uid=99)

        with patch("authapp.smooth_jobs._apply_to_job") as mock_apply:
            result = apply_external_jobs_for_user(self.user)

        mock_apply.assert_not_called()
        self.assertEqual(result, [])

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_submitted_result_sets_applied_status(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        job = make_external_job(self.user)
        mock_apply.return_value = {"status": "submitted", "url": job.apply_url}

        results = apply_external_jobs_for_user(self.user)

        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.APPLIED)
        self.assertEqual(results[0]["status"], JobStatus.APPLIED)

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_failed_result_sets_retry_scheduled_status(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        job = make_external_job(self.user)
        mock_apply.return_value = {"status": "failed", "url": job.apply_url}

        apply_external_jobs_for_user(self.user)

        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.Retry_Scheduled)

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_retry_scheduled_result_sets_retry_scheduled_status(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        job = make_external_job(self.user)
        mock_apply.return_value = {"status": "retry_scheduled", "url": job.apply_url}

        apply_external_jobs_for_user(self.user)

        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.Retry_Scheduled)

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_exception_during_apply_sets_retry_scheduled(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        job = make_external_job(self.user)
        mock_apply.side_effect = Exception("Smooth API timeout")

        apply_external_jobs_for_user(self.user)

        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.Retry_Scheduled)

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_uses_apply_url_when_available(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        job = make_external_job(
            self.user,
            apply_url="https://apply.example.com/apply",
            job_url="https://jobs.example.com/job",
        )
        mock_apply.return_value = {"status": "submitted", "url": job.apply_url}

        apply_external_jobs_for_user(self.user)

        url_used = mock_apply.call_args[0][0]
        self.assertEqual(url_used, "https://apply.example.com/apply")

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_falls_back_to_job_url_when_apply_url_empty(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        job = make_external_job(
            self.user,
            apply_url="",
            job_url="https://jobs.example.com/job",
        )
        mock_apply.return_value = {"status": "submitted", "url": job.job_url}

        apply_external_jobs_for_user(self.user)

        url_used = mock_apply.call_args[0][0]
        self.assertEqual(url_used, "https://jobs.example.com/job")

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_processes_multiple_jobs_and_returns_all_results(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        make_external_job(self.user, uid=1)
        make_external_job(self.user, uid=2)
        mock_apply.return_value = {"status": "submitted", "url": ""}

        results = apply_external_jobs_for_user(self.user)

        self.assertEqual(len(results), 2)
        self.assertEqual(mock_apply.call_count, 2)

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_respects_remaining_daily_quota(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        # 3 already applied today → only 2 slots remain out of 5
        for i in range(3):
            make_external_job(self.user, status=JobStatus.APPLIED, uid=i)
        # 5 pending, but only 2 should be processed
        for i in range(10, 15):
            make_external_job(self.user, status=JobStatus.IN_PROGRESS, uid=i)
        mock_apply.return_value = {"status": "submitted", "url": ""}

        results = apply_external_jobs_for_user(self.user)

        self.assertEqual(len(results), 2)
        self.assertEqual(mock_apply.call_count, 2)

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_sleep_called_between_jobs_but_not_after_last(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        make_external_job(self.user, uid=1)
        make_external_job(self.user, uid=2)
        make_external_job(self.user, uid=3)
        mock_apply.return_value = {"status": "submitted", "url": ""}

        apply_external_jobs_for_user(self.user)

        # 3 jobs → sleep called 2 times (between job 1→2 and 2→3, NOT after 3)
        self.assertEqual(mock_sleep.call_count, 2)

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_no_sleep_for_single_job(self, mock_apply, mock_sleep):
        make_smooth_account(self.user)
        make_external_job(self.user)
        mock_apply.return_value = {"status": "submitted", "url": ""}

        apply_external_jobs_for_user(self.user)

        mock_sleep.assert_not_called()

    @patch("authapp.smooth_jobs.time.sleep")
    @patch("authapp.smooth_jobs._apply_to_job")
    def test_api_key_passed_to_apply(self, mock_apply, mock_sleep):
        make_smooth_account(self.user, api_key="my-secret-key")
        make_external_job(self.user)
        mock_apply.return_value = {"status": "submitted", "url": ""}

        apply_external_jobs_for_user(self.user)

        api_key_used = mock_apply.call_args[0][2]
        self.assertEqual(api_key_used, "my-secret-key")
