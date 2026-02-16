import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta

import dotenv
import requests
from celery import shared_task
from django.contrib.auth.models import User
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from django.utils.html import strip_tags
from redis import Redis

from .logger import setup_logger
from .models import UserReports
from .scraper_jobs import apply_for_user_jobs
from .utils import generate_user_text_rag, scrape_and_save_jobs_for_title

logger = setup_logger(__name__)

dotenv.load_dotenv()

# Connect to Redis
redis_client = Redis(host="localhost", port=6379, db=0)


def _should_mark_report_pending(reporting_frequency, delivered_on, now):
    """Determine whether a report should be marked pending based on frequency."""
    if not delivered_on:
        return True

    time_diff = now - delivered_on
    if reporting_frequency == "daily":
        return time_diff >= timedelta(days=1)
    if reporting_frequency == "weekly":
        return time_diff >= timedelta(weeks=1)
    if reporting_frequency == "monthly":
        return time_diff >= timedelta(days=30)
    return False


def _build_report_url(user_id):
    base_url = os.getenv("Generate_REPORT")
    if not base_url:
        return None
    return f"{base_url}{user_id}"


def safe_job_search_for_user(user):
    """Safely perform job search for a single user with Redis locking."""
    user_lock = redis_client.lock(f"job-search-lock:{user.pk}", timeout=300)

    if not user_lock.acquire(blocking=False):
        logger.warning(
            f"Skipping user {user.username} — job search already in progress",
            extra={"user_id": user.id},
        )
        return

    try:
        logger.info("Lock acquired for job search", extra={"user_id": user.id, "email": user.email})
        success, message = scrape_and_save_jobs_for_title(user)

        if success:
            logger.info(message, extra={"user_id": user.id})
        else:
            logger.warning(message, extra={"user_id": user.id})

    except Exception as e:
        logger.error(
            "Error processing user job search",
            extra={"user_id": user.id, "email": user.email, "error": str(e)},
        )
    finally:
        user_lock.release()
        logger.info("Lock released for job search", extra={"user_id": user.id})


@shared_task
def run_job_search_for_all_users(max_workers=5):
    """Run concurrent job search for all users."""
    task_lock = redis_client.lock("global-job-search-task-lock", timeout=1800)
    if not task_lock.acquire(blocking=False):
        logger.warning("Another job search task is already running. Aborting.")
        return

    try:
        users = list(User.objects.all())
        logger.info(f"Starting concurrent job search for {len(users)} users with {max_workers} workers")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(safe_job_search_for_user, user): user for user in users}
            for future in as_completed(futures):
                user = futures[future]
                try:
                    future.result()
                except Exception as e:
                    logger.error(
                        "Failed to process job search for user",
                        extra={"user_id": user.id, "email": user.email, "error": str(e)},
                    )
                time.sleep(5)

        logger.info("Completed job search for all users")
    finally:
        task_lock.release()
        logger.info("Global job search task lock released")


def safe_apply_for_user_jobs(user):
    """Apply for jobs for a specific user using per-user lock."""
    user_lock = redis_client.lock(f"user-lock:{user.pk}", timeout=300)

    if not user_lock.acquire(blocking=False):
        logger.info(
            f"Skipping user {user.username} — already being processed.",
            extra={"user_id": user.id},
        )
        return

    try:
        logger.info("Lock acquired for apply flow", extra={"user_id": user.id})
        apply_for_user_jobs(user)
    finally:
        user_lock.release()
        logger.info("Lock released for apply flow", extra={"user_id": user.id})


@shared_task
def run_single_scraper():
    """Run the job application scraper for randomized users with global lock."""
    task_lock = redis_client.lock("global-scraper-task-lock", timeout=600)

    if not task_lock.acquire(blocking=False):
        logger.warning("Another run_single_scraper task is already running. Aborting.")
        return

    logger.info("run_single_scraper started and acquired global lock")

    try:
        users = list(User.objects.order_by("?")[:11])
        logger.info("Users to be processed", extra={"users": [u.username for u in users]})

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {executor.submit(safe_apply_for_user_jobs, user): user for user in users}
            for future in as_completed(futures):
                user = futures[future]
                try:
                    future.result()
                except Exception as e:
                    logger.error(
                        "Failed to process user in scraper",
                        extra={"user_id": user.pk, "error": str(e)},
                    )

    finally:
        task_lock.release()
        logger.info("Global scraper task lock released. Task complete")


@shared_task
def report_frequency():
    """Check report frequency for each user and send report emails if pending."""
    now = timezone.now()
    users = User.objects.all()

    for user in users:
        user_report = UserReports.objects.filter(user_id=user).first()
        if not user_report:
            continue

        delivered_on = user_report.delivered_on
        reporting_frequency = user_report.reporting_frequency
        user_report.is_pending = _should_mark_report_pending(reporting_frequency, delivered_on, now)

        user_report.save()

        if not user_report.is_pending:
            continue

        api_url = _build_report_url(user.id)
        if not api_url:
            logger.error("Generate_REPORT env var is not set", extra={"user_id": user.id})
            continue

        try:
            response = requests.get(api_url, timeout=30)
        except requests.RequestException as e:
            logger.error(
                "Failed to call report generation endpoint",
                extra={"user_id": user.id, "error": str(e)},
            )
            continue

        if response.status_code == 200:
            html_content = response.text
            text_content = strip_tags(html_content)
            email_message = EmailMultiAlternatives(
                subject=f"HireOne {user_report.reporting_frequency} Report {user_report.report_type}",
                body=text_content,
                from_email=os.getenv("EMAIL_HOST_USER"),
                to=[user.email],
            )
            email_message.attach_alternative(html_content, "text/html")
            result = email_message.send(fail_silently=False)
            logger.info(f"Email send result: {result}")

            user_report.delivered_on = now
            user_report.is_pending = False
            user_report.save()
            logger.info(f"Report sent to {user.email}")
        else:
            logger.error(
                "Failed to generate report for user",
                extra={"user_id": user.id, "status_code": response.status_code},
            )


@shared_task
def change_report_frequency():
    """Update is_pending based on report frequency without sending emails."""
    now = timezone.now()
    users = User.objects.all()

    for user in users:
        user_report = UserReports.objects.filter(user_id=user).first()
        if not user_report:
            continue

        delivered_on = user_report.delivered_on
        frequency = user_report.reporting_frequency
        user_report.is_pending = _should_mark_report_pending(frequency, delivered_on, now)

        user_report.save()


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def generate_rag_task(self, user_id):
    try:
        status, message = generate_user_text_rag(user_id)
        if not status:
            raise RuntimeError(message)

        logger.info(f"[RAG] Updated successfully for user {user_id}: {message}")
        return True

    except Exception as e:
        logger.error(f"[RAG] Error for user {user_id}: {str(e)}")
        raise self.retry(exc=e)
