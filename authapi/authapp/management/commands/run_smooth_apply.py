"""
Management command to run smooth external job apply for one or all users.

Jobs are applied one by one with real-time output after each result.
If a user has no Smooth API key, it auto-provisions one via smooth_scraper.

Usage:
    python manage.py run_smooth_apply                        # all users
    python manage.py run_smooth_apply --user-id 5            # single user
    python manage.py run_smooth_apply --user-id 5 --dry-run  # show jobs without applying
"""

import sys
import os
import time

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.jobs.models import JobStatus
from apps.linkedin.models import SmoothAccount
from apps.profiles.models import UserFiles
from authapp.smooth_jobs import (
    DAILY_APPLY_LIMIT,
    STATUS_MAP,
    _applied_today_count,
    _get_external_jobs,
    _get_resume_path,
    _apply_to_job,
    _resolve_linkedin_apply_url,
)


def _provision_smooth_account(user, stdout, style) -> SmoothAccount | None:
    stdout.write(style.WARNING("  ✗ No Smooth API key found — provisioning a new account..."))

    repo_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from scripts.smooth_scraper import run_for_user
    except ImportError as e:
        stdout.write(style.ERROR(f"  ✗ Cannot import smooth_scraper: {e}"))
        return None

    try:
        stdout.write("    Running browser automation (this may take ~2 minutes)...")
        smooth_email, smooth_password, api_key = run_for_user(user_id=user.pk, headless=True)

        account, created = SmoothAccount.objects.update_or_create(
            user=user,
            defaults={
                "smooth_email":    smooth_email,
                "smooth_password": smooth_password,
                "smooth_api_key":  api_key,
            },
        )
        action = "created" if created else "updated"
        stdout.write(style.SUCCESS(f"  ✓ Smooth account {action}: {smooth_email}"))
        stdout.write(style.SUCCESS(f"  ✓ API key saved to DB"))
        return account

    except Exception as e:
        stdout.write(style.ERROR(f"  ✗ Provisioning failed: {e}"))
        return None


class Command(BaseCommand):
    help = "Apply external jobs via Smooth.sh one by one with live output"

    def add_arguments(self, parser):
        parser.add_argument(
            "--user-id",
            type=int,
            default=None,
            help="Run for a single user ID only",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show pending jobs and account status without actually applying",
        )

    def handle(self, *args, **options):
        user_id = options["user_id"]
        dry_run = options["dry_run"]

        if user_id:
            try:
                users = [User.objects.get(pk=user_id)]
            except User.DoesNotExist:
                raise CommandError(f"User with id={user_id} not found")
        else:
            users = list(User.objects.all())

        self.stdout.write(self.style.MIGRATE_HEADING(
            f"\n{'[DRY RUN] ' if dry_run else ''}Smooth Apply — {len(users)} user(s)"
        ))

        total_applied = 0
        total_failed  = 0
        total_skipped = 0

        for user in users:
            self.stdout.write(f"\n{'─' * 60}")
            self.stdout.write(self.style.HTTP_INFO(
                f"User: {user.username} (id={user.pk}, email={user.email})"
            ))

            # ── Smooth account / API key ────────────────────────────────────────
            smooth = SmoothAccount.objects.filter(user=user).first()

            if not smooth or not smooth.smooth_api_key:
                if dry_run:
                    self.stdout.write(self.style.WARNING(
                        "  ✗ No Smooth API key  [DRY RUN — skipping provisioning]"
                    ))
                    total_skipped += 1
                    continue

                smooth = _provision_smooth_account(user, self.stdout, self.style)
                if not smooth:
                    total_skipped += 1
                    continue
            else:
                self.stdout.write("  ✓ Smooth API key found")

            # ── Resume ──────────────────────────────────────────────────────────
            try:
                resume_path = _get_resume_path(user)
            except FileNotFoundError:
                self.stdout.write(self.style.WARNING("  ✗ No resume on file — skipping"))
                total_skipped += 1
                continue

            resume = UserFiles.objects.filter(user_id=user).first()
            self.stdout.write(f"  ✓ Resume: {resume.resumeName}  ({resume_path})")

            # ── Daily quota ─────────────────────────────────────────────────────
            applied_today = _applied_today_count(user)
            remaining     = DAILY_APPLY_LIMIT - applied_today
            self.stdout.write(
                f"  Daily quota: {applied_today}/{DAILY_APPLY_LIMIT} used, "
                f"{remaining} remaining"
            )

            if remaining <= 0:
                self.stdout.write(self.style.WARNING("  ✗ Daily limit reached — skipping"))
                total_skipped += 1
                continue

            # ── Pending external jobs ───────────────────────────────────────────
            pending_jobs = _get_external_jobs(user, limit=remaining)
            if not pending_jobs:
                self.stdout.write("  No pending external jobs")
                total_skipped += 1
                continue

            self.stdout.write(
                f"\n  {len(pending_jobs)} job(s) to apply:"
            )

            if dry_run:
                for job in pending_jobs:
                    url = job.apply_url or job.job_url
                    self.stdout.write(
                        f"    • [{job.status}] {job.job_title} @ {job.company_name}  →  {url}"
                    )
                self.stdout.write(self.style.WARNING("  [DRY RUN] Skipping actual apply"))
                continue

            # ── Apply one by one ────────────────────────────────────────────────
            for i, job in enumerate(pending_jobs, 1):
                url = job.apply_url or job.job_url

                # Resolve LinkedIn job page to the real external apply URL
                resolved_url = _resolve_linkedin_apply_url(url)
                if resolved_url != url:
                    self.stdout.write(self.style.SUCCESS(
                        f"        ✓ Resolved LinkedIn URL → {resolved_url}"
                    ))
                    job.apply_url = resolved_url
                    job.save(update_fields=["apply_url"])
                    url = resolved_url

                self.stdout.write(
                    f"\n  [{i}/{len(pending_jobs)}] {job.job_title} @ {job.company_name}"
                )
                self.stdout.write(f"        URL    : {url}")
                self.stdout.write(f"        Status : {job.status}")
                self.stdout.write(f"        Applying...")

                try:
                    result      = _apply_to_job(url, resume_path, smooth.smooth_api_key)
                    new_status  = STATUS_MAP.get(result["status"], JobStatus.Retry_Scheduled)
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f"        ✗ Error: {e}"))
                    new_status = JobStatus.Retry_Scheduled

                # Save status to DB immediately
                job.status = new_status
                job.save(update_fields=["status"])

                if new_status == JobStatus.APPLIED:
                    self.stdout.write(self.style.SUCCESS(
                        f"        ✓ APPLIED"
                    ))
                    total_applied += 1
                else:
                    self.stdout.write(self.style.WARNING(
                        f"        ↺ RETRY SCHEDULED"
                    ))
                    total_failed += 1

                # Pause between jobs (skip after last)
                if i < len(pending_jobs):
                    self.stdout.write("        Waiting 3s before next job...")
                    time.sleep(3)

        # ── Summary ─────────────────────────────────────────────────────────────
        self.stdout.write(f"\n{'═' * 60}")
        self.stdout.write(self.style.MIGRATE_HEADING("Summary"))
        if not dry_run:
            self.stdout.write(self.style.SUCCESS(f"  Applied:  {total_applied}"))
            self.stdout.write(self.style.WARNING(f"  Retried:  {total_failed}"))
        self.stdout.write(f"  Skipped:  {total_skipped}")
        self.stdout.write(f"  Run at:   {timezone.now().strftime('%Y-%m-%d %H:%M:%S %Z')}\n")
