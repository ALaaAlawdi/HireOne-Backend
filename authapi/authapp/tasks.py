from celery import shared_task
from django.contrib.auth.models import User
from apps.reports.models import UserReports
from apps.profiles.models import UserPreferences
from .utils import generate_user_text_rag
from .linkedin_job_scraper import scrape_and_save_jobs_for_user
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

        success, message = scrape_and_save_jobs_for_user(user)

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
    Run job search IN PARALLEL for every eligible user (has job_titles and job_locations set).
    """
    import concurrent.futures

    task_lock = redis_client.lock("global-job-search-task-lock", timeout=7200)
    if not task_lock.acquire(blocking=False):
        logger.warning("Another job search scheduling task is already running. Aborting.")
        return

    def _run_user(user_id):
        user_lock = redis_client.lock(f"job-search-lock:{user_id}", timeout=3600)
        if not user_lock.acquire(blocking=False):
            logger.warning("Skipping user — job search already in progress", extra={"user_id": user_id})
            return
        try:
            user = User.objects.get(pk=user_id)
            logger.info(f"[Thread] Starting job search for user {user_id}")
            success, message = scrape_and_save_jobs_for_user(user)
            if success:
                logger.info(message, extra={"user_id": user_id})
            else:
                logger.warning(message, extra={"user_id": user_id})
        except User.DoesNotExist:
            logger.warning(f"User {user_id} not found — skipping job search")
        except Exception as e:
            logger.error(f"Job search error for user {user_id}: {e}", exc_info=True)
        finally:
            try:
                user_lock.release()
            except Exception:
                pass

    try:
        user_ids = list(
            UserPreferences.objects.exclude(job_titles=[])
            .exclude(job_titles__isnull=True)
            .exclude(job_locations=[])
            .exclude(job_locations__isnull=True)
            .order_by("user_id")
            .values_list("user_id", flat=True)
        )
        if not user_ids:
            logger.info("No eligible users for job search — skipping.")
            return

        logger.info(f"Running job search for {len(user_ids)} users (5 threads at a time)")

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            executor.map(_run_user, user_ids)

        logger.info("Job search finished for all users.")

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
    Run Easy Apply IN PARALLEL for every user.
    """
    import concurrent.futures
    from .easy_apply_jobs import apply_easy_jobs_for_user

    task_lock = redis_client.lock("global-scraper-task-lock", timeout=7200)
    if not task_lock.acquire(blocking=False):
        logger.warning("Another run_single_scraper task is already running. Aborting.")
        return

    def _run_user(user_id):
        user_lock = redis_client.lock(f"user-lock:{user_id}", timeout=3600)
        if not user_lock.acquire(blocking=False):
            logger.warning(f"Skipping user {user_id} — scraper already running")
            return
        try:
            user = User.objects.get(pk=user_id)
            logger.info(f"[Thread] Starting Easy Apply for user {user_id}")
            apply_easy_jobs_for_user(user)
        except User.DoesNotExist:
            logger.warning(f"User {user_id} not found — skipping")
        except RuntimeError as e:
            logger.warning(f"Scraper skipped for user {user_id}: {e}")
        except Exception as e:
            logger.error(f"Scraper error for user {user_id}: {e}", exc_info=True)
        finally:
            try:
                user_lock.release()
            except Exception:
                pass

    try:
        user_ids = list(User.objects.order_by("id").values_list("id", flat=True))
        if not user_ids:
            logger.info("No users found — skipping scraper run.")
            return

        logger.info(f"Running easy apply for {len(user_ids)} users (5 threads at a time)")

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            executor.map(_run_user, user_ids)

        logger.info("Easy apply finished for all users.")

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
        from apps.profiles.models import UserFiles
        from apps.linkedin.models import SmoothAccount

        # Only queue users who have both a resume and active LinkedIn credentials
        users_with_resume = set(UserFiles.objects.values_list("user_id", flat=True))
        users_with_creds  = set(
            SmoothAccount.objects.filter(is_linkedin_active=True)
            .exclude(smooth_email="")
            .values_list("user_id", flat=True)
        )
        eligible_ids = sorted(users_with_resume & users_with_creds)

        logger.info(f"Scheduling smooth apply for {len(eligible_ids)} eligible users ({STAGGER_SECONDS}s apart)")

        for i, user_id in enumerate(eligible_ids):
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
    Skips immediately if an account already exists or another task is provisioning
    the same user (Redis lock).
    """
    import sys
    import os as _os
    repo_root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    from scripts.smooth_scraper import run_for_user
    from apps.linkedin.models import SmoothAccount

    # Skip if account is already fully provisioned
    if SmoothAccount.objects.filter(user_id=user_id).exclude(smooth_api_key="").exists():
        logger.info("Smooth account already exists — skipping", extra={"user_id": user_id})
        return

    lock = redis_client.lock(f"smooth-provision-lock:{user_id}", timeout=300)
    if not lock.acquire(blocking=False):
        logger.warning("Smooth provisioning already in progress — skipping", extra={"user_id": user_id})
        return

    try:
        # Re-check after acquiring lock (another worker may have just finished)
        if SmoothAccount.objects.filter(user_id=user_id).exclude(smooth_api_key="").exists():
            logger.info("Smooth account created by concurrent task — skipping", extra={"user_id": user_id})
            return
        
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
    finally:
        try:
            lock.release()
        except Exception:
            pass


@shared_task
def backfill_smooth_accounts():
    """Find users without a SmoothAccount and queue provisioning for each.
    Skips users whose provisioning is already in progress (Redis lock held)."""
    from apps.linkedin.models import SmoothAccount
    provisioned_ids = set(
        SmoothAccount.objects.exclude(smooth_api_key="").values_list("user_id", flat=True)
    )
    missing = User.objects.exclude(id__in=provisioned_ids)
    count = 0
    for user in missing:
        lock_key = f"smooth-provision-lock:{user.pk}"
        if redis_client.exists(lock_key):
            logger.info(f"[backfill_smooth_accounts] Provisioning already running for user {user.pk} — skipping")
            continue
        provision_smooth_account.delay(user.pk)
        count += 1
    logger.info(f"[backfill_smooth_accounts] Queued provisioning for {count} user(s)")


# ────────────────────────────────────────────────────────────────
# Extract External Apply URL Tasks
# ────────────────────────────────────────────────────────────────

@shared_task
def extract_apply_urls_for_single_user(user_id: int):
    """Extract and save external apply_url for all external jobs belonging to one user."""
    from .extract_apply_urls import extract_apply_urls_for_user
    from .easy_apply_jobs import LoginBlockedError
    try:
        user = User.objects.get(pk=user_id)
        count = extract_apply_urls_for_user(user)
        logger.info(f"[extract_apply_urls] Saved {count} URL(s) for user {user_id}")
    except LoginBlockedError as e:
        logger.warning(f"[extract_apply_urls] Login blocked for user {user_id}: {e}")
    except User.DoesNotExist:
        logger.warning(f"[extract_apply_urls] User {user_id} not found")
    except Exception as e:
        logger.error(f"[extract_apply_urls] Error for user {user_id}: {e}", exc_info=True)


@shared_task
def extract_apply_urls_for_all_users():
    """Extract external apply URLs for every user with missing apply URLs."""
    import concurrent.futures
    from apps.jobs.models import UserJobs as _UserJobs

    user_ids = list(
        _UserJobs.objects.filter(is_easy_apply=False, apply_url="")
        .exclude(job_url="")
        .values_list("user_id_id", flat=True)
        .distinct()
        .order_by("user_id_id")
    )
    if not user_ids:
        logger.info("[extract_apply_urls] No users with missing apply_urls — skipping")
        return

    logger.info(f"[extract_apply_urls] Processing {len(user_ids)} user(s) (5 threads at a time)")

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        ex.map(lambda uid: extract_apply_urls_for_single_user.delay(uid), user_ids)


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
    except FileNotFoundError as e:
        logger.warning(f"Smooth apply skipped — {e}", extra={"user_id": user_id})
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
        # _create_or_load_session,  # commented out — using local Playwright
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

    # steel_client, session = _create_or_load_session(user)  # commented out — using local Playwright
    try:
        with sync_playwright() as pw:
            # browser = pw.chromium.connect_over_cdp(  # commented out — Steel CDP connection
            #     f"wss://connect.steel.dev?apiKey={os.getenv('STEEL_API_KEY')}&sessionId={session.id}"
            # )
            # context = browser.contexts[0]
            browser = pw.chromium.launch(headless=False)
            context = browser.new_context(
                locale="en-US",
                extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
            )
            page = context.new_page()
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
        # try:
        #     steel_client.sessions.release(session.id)  # commented out — Steel session release
        # except Exception:
        #     pass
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


# ────────────────────────────────────────────────────────────────
# Master Coordinator — runs all tasks simultaneously
# ────────────────────────────────────────────────────────────────

@shared_task
def run_all_tasks():
    """
    Fire all main tasks at once as independent Celery tasks so they run
    simultaneously (each in its own worker):
      - Job search      (5 users at a time)
      - Easy Apply      (5 users at a time)
      - Extract URLs    (5 users at a time)
      - Smooth Apply    (all users, staggered 60 s apart)
    """
    logger.info("[run_all_tasks] Firing all tasks simultaneously")

    run_job_search_for_all_users.delay()
    run_single_scraper.delay()
    extract_apply_urls_for_all_users.delay()
    run_smooth_apply_for_all_users.delay()

    logger.info("[run_all_tasks] All tasks queued")
