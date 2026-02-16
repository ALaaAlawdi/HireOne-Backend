import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import dotenv
from celery import shared_task
from django.contrib.auth.models import User
from redis import Redis

from .logger import setup_logger
from .scraper_jobs import apply_for_user_jobs
from .utils import generate_user_text_rag, scrape_and_save_jobs_for_title

logger = setup_logger(__name__)

dotenv.load_dotenv()

# Connect to Redis
redis_client = Redis(host="localhost", port=6379, db=0)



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
    """Backward-compatible wrapper delegating to reporting app task."""
    from reporting.tasks import report_frequency as reporting_report_frequency

    return reporting_report_frequency()


@shared_task
def change_report_frequency():
    """Backward-compatible wrapper delegating to reporting app task."""
    from reporting.tasks import change_report_frequency as reporting_change_report_frequency

    return reporting_change_report_frequency()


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
