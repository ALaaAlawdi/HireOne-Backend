from celery import shared_task
from django.contrib.auth.models import User
from apps.reports.models import UserReports
from apps.profiles.models import UserPreferences
from .utils import scrape_and_save_jobs_for_title, generate_user_text_rag
from django.utils import timezone
from datetime import timedelta
from django.conf import settings

from redis import Redis
from django.utils.html import strip_tags
from django.core.mail import EmailMultiAlternatives
import requests
import os
import dotenv
from apps.core.logger import setup_logger

logger = setup_logger(__name__)

dotenv.load_dotenv()

# Connect to Redis — parse host/port from CELERY_BROKER_URL so Docker and local envs both work
from urllib.parse import urlparse as _urlparse
_redis_url = _urlparse(os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"))
redis_client = Redis(host=_redis_url.hostname, port=_redis_url.port or 6379, db=0)


# ────────────────────────────────────────────────────────────────
# Job Search Tasks
# ────────────────────────────────────────────────────────────────

@shared_task
def run_job_search_for_single_user(user_id):
    """
    Run job search for a single user. Called with a staggered countdown
    by run_job_search_for_all_users so users are processed at different times.
    """
    user_lock = redis_client.lock(f"job-search-lock:{user_id}", timeout=1800)

    if not user_lock.acquire(blocking=False):
        logger.warning("Skipping user — job search already in progress",
                       extra={"user_id": user_id})
        return

    try:
        user = User.objects.get(pk=user_id)
        logger.info("Starting job search", extra={"user_id": user_id, "email": user.email})

        success, message = scrape_and_save_jobs_for_title(user)

        if success:
            logger.info(message, extra={"user_id": user_id})
        else:
            logger.warning(message, extra={"user_id": user_id})

    except User.DoesNotExist:
        logger.warning(f"User {user_id} not found — skipping job search")
    except Exception as e:
        logger.error(f"Error processing job search for user {user_id}: {e}", exc_info=True)
    finally:
        try:
            user_lock.release()
        except Exception:
            pass
        logger.info("Lock released for job search", extra={"user_id": user_id})


@shared_task
def run_job_search_for_all_users():
    """
    Schedules a staggered job search for every user so they are NOT all
    searched at the same moment. Each user's task is dispatched with an
    increasing countdown (STAGGER_SECONDS apart), spreading the load over time.
    """
    STAGGER_SECONDS = 0  # workers pick up tasks as they become free (concurrency controls parallelism)

    task_lock = redis_client.lock("global-job-search-task-lock", timeout=1800)

    if not task_lock.acquire(blocking=False):
        logger.warning("Another job search scheduling task is already running. Aborting.")
        return

    try:
        user_ids = list(
            UserPreferences.objects.exclude(job_titles=[])
            .exclude(job_titles__isnull=True)
            .exclude(job_locations=[])
            .exclude(job_locations__isnull=True)
            .values_list("user_id", flat=True)
        )
        logger.info(
            f"Scheduling staggered job search for {len(user_ids)} users "
            f"({STAGGER_SECONDS}s apart)"
        )

        for i, user_id in enumerate(user_ids):
            countdown = i * STAGGER_SECONDS
            run_job_search_for_single_user.apply_async(
                args=[user_id],
                countdown=countdown,
            )
            logger.info(f"User {user_id} scheduled in {countdown}s")

        logger.info("All user job searches have been scheduled.")

    finally:
        task_lock.release()
        logger.info("Global job search scheduling lock released")


# ────────────────────────────────────────────────────────────────
# Job Application Scraper Tasks
# ────────────────────────────────────────────────────────────────

@shared_task
def run_scraper_for_single_user(user_id):
    """
    Apply for jobs for ONE user. Runs in the 'browser' queue so that
    only one browser is open at a time on the server.
    Routed to: browser queue (concurrency=1).
    """
    user_lock = redis_client.lock(f"user-lock:{user_id}", timeout=300)

    if not user_lock.acquire(blocking=False):
        logger.warning("Skipping user — scraper already running", extra={"user_id": user_id})
        return

    try:
        user = User.objects.get(pk=user_id)
        logger.info("Starting Easy Apply scraper", extra={"user_id": user_id})
        from .easy_apply_jobs import apply_easy_jobs_for_user
        apply_easy_jobs_for_user(user)
    except User.DoesNotExist:
        logger.warning(f"User {user_id} not found — skipping scraper")
    except RuntimeError as e:
        # Expected pre-conditions not met (no credentials, no resume, etc.)
        logger.warning(f"Scraper skipped for user {user_id}: {e}")
    except Exception as e:
        logger.error(f"Scraper error for user {user_id}: {e}", exc_info=True)
    finally:
        try:
            user_lock.release()
        except Exception:
            pass
        logger.info("Scraper lock released", extra={"user_id": user_id})


@shared_task
def run_single_scraper():
    """
    Schedule job-application scraping for a batch of users.
    Instead of opening 10 browsers at once (old behaviour), each user is
    dispatched as a separate task to the 'browser' queue which runs with
    concurrency=1 — so browsers open one at a time, protecting the server.
    """
    task_lock = redis_client.lock("global-scraper-task-lock", timeout=600)

    if not task_lock.acquire(blocking=False):
        logger.warning("Another run_single_scraper task is already running. Aborting.")
        return

    try:
        # Pick a random batch; keep small for low-resource servers
        MAX_BATCH = int(os.getenv("SCRAPER_BATCH_SIZE", 10))
        users = list(User.objects.order_by("?")[:MAX_BATCH])
        logger.info(f"Scheduling scraper for {len(users)} users (one at a time via browser queue)")

        for i, user in enumerate(users):
            # Small stagger so the queue doesn't get flooded all at once
            countdown = i * int(os.getenv("SCRAPER_STAGGER_SECONDS", 30))
            run_scraper_for_single_user.apply_async(
                args=[user.pk],
                countdown=countdown,
            )
            logger.info(f"User {user.pk} scraper scheduled in {countdown}s")

    finally:
        task_lock.release()
        logger.info("Global scraper scheduling lock released.")


@shared_task
def run_smooth_apply_for_all_users():
    """
    Scheduled coordinator (runs daily via Celery Beat).
    Fans out one `run_smooth_apply_for_user` task per user, staggered
    60 s apart so the browser queue is never flooded.
    Each per-user task enforces its own 5-jobs-per-day cap.
    """
    STAGGER_SECONDS = 60

    task_lock = redis_client.lock("global-smooth-apply-lock", timeout=3600)
    if not task_lock.acquire(blocking=False):
        logger.warning("Smooth apply scheduling already running — aborting.")
        return

    try:
        user_ids = list(User.objects.values_list("id", flat=True))
        logger.info(f"Scheduling smooth apply for {len(user_ids)} users ({STAGGER_SECONDS}s apart)")

        for i, user_id in enumerate(user_ids):
            countdown = i * STAGGER_SECONDS
            run_smooth_apply_for_user.apply_async(args=[user_id], countdown=countdown)
            logger.info(f"Smooth apply for user {user_id} scheduled in {countdown}s")

    finally:
        task_lock.release()
        logger.info("Global smooth apply scheduling lock released.")


# ────────────────────────────────────────────────────────────────
# Reporting Tasks
# ────────────────────────────────────────────────────────────────

def _compute_pending_status(user_report, now):
    """
    Determine whether a user's report is due based on their reporting frequency.
    Returns True if a report should be sent/marked pending, False otherwise.
    """
    delivered_on = user_report.delivered_on

    if not delivered_on:
        return True

    time_diff = now - delivered_on
    frequency = user_report.reporting_frequency

    if frequency == "daily" and time_diff >= timedelta(days=1):
        return True
    if frequency == "weekly" and time_diff >= timedelta(weeks=1):
        return True
    if frequency == "monthly" and time_diff >= timedelta(days=30):
        return True

    return False


@shared_task
def report_frequency():
    """
    Check reporting frequency for each user and send a report email
    if the threshold since last delivery has passed.
    """
    now = timezone.now()

    for user in User.objects.all():
        user_report = UserReports.objects.filter(user_id=user).first()
        if not user_report:
            continue

        user_report.is_pending = _compute_pending_status(user_report, now)
        user_report.save()

        if not user_report.is_pending:
            continue

        api_url = f"{os.getenv('Generate_REPORT')}{user.id}"
        response = requests.get(api_url, timeout=30)

        if response.status_code == 200:
            html_content = response.text
            text_content = strip_tags(html_content)
            logger.debug(
                f"Sending report email via {settings.EMAIL_HOST}",
                extra={"user_id": user.id, "email": user.email}
            )
            email = EmailMultiAlternatives(
                subject=f"HireOne {user_report.reporting_frequency} Report {user_report.report_type}",
                body=text_content,
                from_email=settings.EMAIL_HOST_USER,
                to=[user.email],
            )
            email.attach_alternative(html_content, "text/html")
            result = email.send(fail_silently=False)
            logger.info(f"Email send result: {result}", extra={"user_id": user.id})
            user_report.delivered_on = now
            user_report.is_pending = False
            user_report.save()
            logger.info("Report sent", extra={"user_id": user.id, "email": user.email})
        else:
            logger.error("Failed to generate report", extra={"user_id": user.id})


@shared_task
def change_report_frequency():
    """
    Update is_pending status for all users based on their reporting frequency.
    Does not send emails — that is handled by report_frequency().
    """
    now = timezone.now()

    for user in User.objects.all():
        user_report = UserReports.objects.filter(user_id=user).first()
        if not user_report:
            continue

        user_report.is_pending = _compute_pending_status(user_report, now)
        user_report.save()


# ────────────────────────────────────────────────────────────────
# Smooth External Apply Tasks
# ────────────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def provision_smooth_account(self, user_id: int):
    """
    Create a Smooth.sh account for a newly registered user and save the API key.

    Flow:
      1. Generates a unique cPanel email for the user.
      2. Launches Chrome headlessly via smooth_scraper.run_for_user().
      3. Signs up on smooth.sh and extracts the API key.
      4. Saves email, password, and API key to SmoothAccount.

    Triggered automatically by the User post_save signal on account creation.
    Retries up to 2 times (60 s apart) on failure.
    """
    import sys
    import os as _os
    # Add the repo root to sys.path so scripts/ is importable
    repo_root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    from scripts.smooth_scraper import run_for_user
    from apps.linkedin.models import SmoothAccount

    try:
        logger.info("Provisioning Smooth account", extra={"user_id": user_id})
        smooth_email, smooth_password, api_key = run_for_user(
            user_id=user_id, headless=True
        )
        user = User.objects.get(pk=user_id)
        SmoothAccount.objects.update_or_create(
            user=user,
            defaults={
                "smooth_email":    smooth_email,
                "smooth_password": smooth_password,
                "smooth_api_key":  api_key,
            },
        )
        logger.info(
            "Smooth account provisioned",
            extra={"user_id": user_id, "smooth_email": smooth_email},
        )
    except Exception as e:
        logger.error(
            f"Smooth provisioning failed for user {user_id}: {e}",
            extra={"user_id": user_id},
        )
        raise self.retry(exc=e)


@shared_task
def run_smooth_apply_for_user(user_id: int):
    """
    Apply to all pending external (non-Easy-Apply) jobs for a single user
    using their stored Smooth API key.

    Routed to the 'browser' queue (concurrency=1) to prevent parallel runs.
    """
    from .smooth_jobs import apply_external_jobs_for_user

    lock = redis_client.lock(f"smooth-apply-lock:{user_id}", timeout=600)
    if not lock.acquire(blocking=False):
        logger.warning("Smooth apply already running — skipping", extra={"user_id": user_id})
        return

    try:
        user = User.objects.get(pk=user_id)
        results = apply_external_jobs_for_user(user)
        logger.info(
            f"Smooth apply finished: {len(results)} job(s) processed",
            extra={"user_id": user_id},
        )
        
        return results
    except User.DoesNotExist:
        logger.warning(f"User {user_id} not found — skipping Smooth apply")
    except Exception as e:
        logger.error("Smooth apply error", extra={"user_id": user_id, "error": str(e)})
        raise
    finally:
        try:
            lock.release()
        except Exception:
            pass


# ────────────────────────────────────────────────────────────────
# LinkedIn Profile Update Task
# ────────────────────────────────────────────────────────────────

@shared_task(queue="browser")
def update_linkedin_profile_for_user(user_id: int):
    """
    Write the user's DB profile data to their LinkedIn account via Steel Browser.

    Flow:
      1. Fetch LinkedIn credentials (SmoothAccount email/password).
      2. Create/reuse Steel session (via Steel Profile).
      3. Log in to LinkedIn (skip if already authenticated via profile).
      4. Call update_linkedin_profile(user, page) which fills About, Experience,
         Education, and Certifications sections.

    Routed to the 'browser' queue (concurrency=1).
    """
    from authapp.easy_apply_jobs import (
        _create_or_load_session,
        _get_linkedin_credentials,
        detect_if_logged_in,
        login_linkedin,
    )
    from authapp.linkedin_profile_updater import update_linkedin_profile
    from playwright.sync_api import sync_playwright

    lock = redis_client.lock(f"linkedin-profile-update-lock:{user_id}", timeout=600)
    if not lock.acquire(blocking=False):
        logger.warning("LinkedIn profile update already running — skipping", extra={"user_id": user_id})
        return

    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        logger.warning(f"User {user_id} not found — skipping LinkedIn profile update")
        lock.release()
        return

    email, password = _get_linkedin_credentials(user)
    if not email:
        logger.error(f"No LinkedIn credentials for user {user_id} — skipping profile update")
        lock.release()
        return

    steel_client, session = _create_or_load_session(user)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(
                f"wss://connect.steel.dev?apiKey={os.getenv('STEEL_API_KEY')}&sessionId={session.id}"
            )
            context = browser.contexts[0]
            context.set_extra_http_headers({"Accept-Language": "en-US,en;q=0.9"})
            page = context.pages[0] if context.pages else context.new_page()
            page.wait_for_timeout(3_000)

            if not detect_if_logged_in(page):
                login_linkedin(page, email, password)
            if not detect_if_logged_in(page):
                raise RuntimeError("Not logged in after login attempt — aborting profile update")

            update_linkedin_profile(user, page)
            logger.info(f"LinkedIn profile updated for user {user_id}")

    except Exception as e:
        logger.error(f"LinkedIn profile update error for user {user_id}: {e}", exc_info=True)
        raise
    finally:
        try:
            steel_client.sessions.release(session.id)
        except Exception:
            pass
        try:
            lock.release()
        except Exception:
            pass


# ────────────────────────────────────────────────────────────────
# RAG Tasks
# ────────────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def generate_rag_task(self, user_id):
    try:
        status, message = generate_user_text_rag(user_id)

        if not status:
            raise Exception(message)

        logger.info(f"[RAG] Updated successfully for user {user_id}: {message}")
        return True

    except Exception as e:
        logger.error(f"[RAG] Error for user {user_id}: {str(e)}")
        raise self.retry(exc=e)
