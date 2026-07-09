"""
Management command to run LinkedIn Easy Apply for one or all users.

Usage:
    python manage.py run_easy_apply                        # all users
    python manage.py run_easy_apply --user-id 14           # single user
    python manage.py run_easy_apply --user-id 14 --dry-run # show jobs without opening browser
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from authapp.easy_apply_jobs import (
    EASY_APPLY_DAILY_LIMIT,
    JOB_STATUS_APPLIED,
    JOB_STATUS_CLOSED,
    JOB_STATUS_DIRECT_APPLY,
    JOB_STATUS_RETRY,
    _applied_today_count,
    _get_easy_apply_jobs,
    _get_linkedin_credentials,
    _get_resume_path,
    apply_easy_jobs_for_user,
)


class Command(BaseCommand):
    help = "Run LinkedIn Easy Apply for one or all users with live output"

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
            help="Show pending jobs and account status without opening a browser",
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
            f"\n{'[DRY RUN] ' if dry_run else ''}LinkedIn Easy Apply — {len(users)} user(s)"
        ))

        total_applied = 0
        total_retried = 0
        total_skipped = 0

        for user in users:
            self.stdout.write(f"\n{'─' * 60}")
            self.stdout.write(self.style.HTTP_INFO(
                f"User: {user.username} (id={user.pk}, email={user.email})"
            ))

            # ── LinkedIn credentials ────────────────────────────────────────────
            email, password = _get_linkedin_credentials(user)
            if not email or not password:
                self.stdout.write(self.style.WARNING(
                    "  ✗ No LinkedIn credentials on file — skipping"
                ))
                total_skipped += 1
                continue

            self.stdout.write(f"  ✓ LinkedIn account: {email}")

            # ── Resume ──────────────────────────────────────────────────────────
            try:
                resume_path = _get_resume_path(user)
            except FileNotFoundError:
                self.stdout.write(self.style.WARNING("  ✗ No resume on file — skipping"))
                total_skipped += 1
                continue

            self.stdout.write(f"  ✓ Resume: {resume_path}")

            # ── Daily quota ─────────────────────────────────────────────────────
            applied_today = _applied_today_count(user)
            remaining     = EASY_APPLY_DAILY_LIMIT - applied_today
            self.stdout.write(
                f"  Daily quota: {applied_today}/{EASY_APPLY_DAILY_LIMIT} used, "
                f"{remaining} remaining"
            )

            if remaining <= 0:
                self.stdout.write(self.style.WARNING("  ✗ Daily limit reached — skipping"))
                total_skipped += 1
                continue

            # ── Pending jobs ────────────────────────────────────────────────────
            pending_jobs = _get_easy_apply_jobs(user)[:remaining]
            if not pending_jobs:
                self.stdout.write("  No pending Easy Apply jobs")
                total_skipped += 1
                continue

            self.stdout.write(f"\n  {len(pending_jobs)} job(s) queued:")
            for job in pending_jobs:
                self.stdout.write(
                    f"    • [{job['status']}] {job['job_title']}  →  {job['job_url']}"
                )

            if dry_run:
                self.stdout.write(self.style.WARNING("  [DRY RUN] Skipping actual apply"))
                continue

            # ── Apply ───────────────────────────────────────────────────────────
            self.stdout.write("\n  Starting Steel session + LinkedIn login...")

            try:
                results = apply_easy_jobs_for_user(user)
            except RuntimeError as e:
                self.stdout.write(self.style.ERROR(f"  ✗ {e}"))
                total_skipped += 1
                continue
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"  ✗ Session error: {e}"))
                total_skipped += 1
                continue

            self.stdout.write("")
            for r in results:
                status = r.get("status", "")
                title  = r.get("job_title", "Unknown")
                error  = r.get("error") or ""

                if status == JOB_STATUS_APPLIED:
                    self.stdout.write(self.style.SUCCESS(f"  ✓ APPLIED        — {title}"))
                    total_applied += 1
                elif status in (JOB_STATUS_RETRY, "retry scheduled"):
                    self.stdout.write(self.style.WARNING(
                        f"  ↺ RETRY          — {title}"
                        + (f"  ({error})" if error else "")
                    ))
                    total_retried += 1
                elif status == JOB_STATUS_DIRECT_APPLY:
                    self.stdout.write(self.style.HTTP_INFO(
                        f"  → DIRECT APPLY   — {title}"
                    ))
                elif status == JOB_STATUS_CLOSED:
                    self.stdout.write(f"  ✗ CLOSED         — {title}")
                else:
                    self.stdout.write(self.style.ERROR(
                        f"  ? {status.upper():12} — {title}"
                        + (f"  ({error})" if error else "")
                    ))

        # ── Summary ─────────────────────────────────────────────────────────────
        self.stdout.write(f"\n{'═' * 60}")
        self.stdout.write(self.style.MIGRATE_HEADING("Summary"))
        if not dry_run:
            self.stdout.write(self.style.SUCCESS(f"  Applied:  {total_applied}"))
            self.stdout.write(self.style.WARNING(f"  Retried:  {total_retried}"))
        self.stdout.write(f"  Skipped:  {total_skipped}")
        self.stdout.write(f"  Run at:   {timezone.now().strftime('%Y-%m-%d %H:%M:%S %Z')}\n")
