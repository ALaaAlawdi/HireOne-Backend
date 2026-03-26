from celery import shared_task
from django.contrib.auth.models import User
from .models import UserApplyTurn,UserReports 
from .utils import  scrape_and_save_jobs_for_title
from .crud.jobs import get_jobs_tiltes
from django.utils import timezone
from datetime import timedelta
from threading import Thread
from django.conf import settings
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from .scraper_jobs import apply_for_user_jobs, apply_external_jobs
from .email_helpers import fetch_last_five_emails
from redis import Redis
from django.core.mail import EmailMessage
from django.utils.html import strip_tags
from django.core.mail import EmailMultiAlternatives 
import requests
import os
import dotenv
from .utils import generate_user_text_rag
from .logger import setup_logger

logger = setup_logger(__name__)

dotenv.load_dotenv()

# Connect to Redis
redis_client = Redis(host='localhost', port=6379, db=0)


def safe_job_search_for_user(user):
    """
    Safely perform job search for a single user with Redis locking
    to prevent duplicate processing.
    """
    user_lock = redis_client.lock(f"job-search-lock:{user.pk}", timeout=300)

    if not user_lock.acquire(blocking=False):
        logger.warning(f"Skipping user {user.username} — job search already in progress", 
                      extra={"user_id": user.id})
        return

    try:
        logger.info(f"Lock acquired for job search", extra={"user_id": user.id, "email": user.email})
        
        # Call the updated function that handles everything internally
        success, message = scrape_and_save_jobs_for_title(user)
        
        if success:
            logger.info(f"{message}", extra={"user_id": user.id})
        else:
            logger.warning(message, extra={"user_id": user.id})
            
    except Exception as e:
        logger.error(
            "Error processing user job search",
            extra={"user_id": user.id, "email": user.email, "error": str(e)}
        )
    finally:
        user_lock.release()
        logger.info(f"Lock released for job search", extra={"user_id": user.id})

@shared_task
def run_job_search_for_all_users(max_workers=5):
    """
    Runs job search for all active users concurrently using ThreadPoolExecutor.
    
    Args:
        max_workers (int): Maximum number of concurrent threads (default: 5)
    """
    # Add global task lock to prevent multiple instances
    task_lock = redis_client.lock("global-job-search-task-lock", timeout=1800)  # 30 min timeout

    if not task_lock.acquire(blocking=False):
        logger.warning("Another job search task is already running. Aborting.")
        return

    try:
        users = list(User.objects.all())
        
        logger.info(f"Starting concurrent job search for {len(users)} users with {max_workers} workers")

        # Use ThreadPoolExecutor for concurrent processing
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all user job search tasks
            futures = {executor.submit(safe_job_search_for_user, user): user for user in users}

            # Process completed tasks
            for future in as_completed(futures):
                user = futures[future]
                try:
                    future.result()  # This will raise any exception that occurred
                except Exception as e:
                    logger.error(
                        f"Failed to process job search for user",
                        extra={"user_id": user.id, "email": user.email, "error": str(e)}
                    )
                
                # Add delay between processing to avoid rate limiting
                # This happens after each user completes
                time.sleep(5)

        logger.info("Completed job search for all users")
        
    finally:
        task_lock.release()
        logger.info("Global job search task lock released")

@shared_task
def run_job_search_for_all_users():
    """
    Runs job search for all active users by retrieving their
    job preferences and scraping/saving jobs.
    """
    users = User.objects.all()
    
    logger.info(f"Starting job search for {users.count()} users")

    for user in users:
        logger.info(f"Processing job search for user", extra={"user_id": user.id, "email": user.email})
        
        try:
            # Call the updated function that handles everything internally
            success, message = scrape_and_save_jobs_for_title(user)
            
            if success:
                logger.info(f"{message}", extra={"user_id": user.id})
            else:
                logger.warning(message, extra={"user_id": user.id})
                
        except Exception as e:
            logger.error(
                "Error processing user",
                extra={"user_id": user.id, "email": user.email, "error": str(e)}
            )
            continue
        
        # Delay between users to avoid rate limiting
        time.sleep(30)


def safe_apply_for_user_jobs(user):
    """Apply for jobs for a specific user, using a Redis lock to prevent duplicate processing."""
    user_lock = redis_client.lock(f"user-lock:{user.pk}", timeout=300)

    if not user_lock.acquire(blocking=False):
        print(f"🔒 Skipping user {user.username} — already being processed.")
        return

    try:
        print(f"🔓 Lock acquired for user {user.username}")
        apply_for_user_jobs(user)
    finally:
        user_lock.release()
        print(f"🔓 Lock released for user {user.username}")


@shared_task
def run_single_scraper():
    """Run the job [application scraper for all users with global & per-user locking."""
    task_lock = redis_client.lock("global-scraper-task-lock", timeout=600)

    if not task_lock.acquire(blocking=False):
        print("⛔ Another run_single_scraper task is already running. Aborting.")
        return

    print("🚀 run_single_scraper started and acquired global lock.")

    # Get all user IDs and shuffle to randomize the processing order
    try:
        users = list(User.objects.order_by("?")[:11])
        # user_ids_to_replace = []
        print(f"User to be processed: {[u.username for u in users ]}")
           
        max_threads = 10
        with ThreadPoolExecutor(max_workers=max_threads) as executor:
                futures = {executor.submit(safe_apply_for_user_jobs, user): user for user in users}

                for future in as_completed(futures):
                    user = futures[future]
                    try:
                        future.result()
                    except Exception as e:
                        print(f"❌ [Error] Failed to process user {user.pk}: {e}")

    finally:
        task_lock.release()
        print("✅ Global task lock released. Task complete.")


def safe_apply_external_jobs(user):
    """Apply external jobs for a user with Redis locking."""
    user_lock = redis_client.lock(f"external-user-lock:{user.pk}", timeout=300)

    if not user_lock.acquire(blocking=False):
        logger.info(f"Skipping user {user.username} -- external apply already in progress.")
        return

    try:
        logger.info(f"Lock acquired for external apply", extra={"user_id": user.id})
        apply_external_jobs(user)
    finally:
        user_lock.release()
        logger.info(f"Lock released for external apply", extra={"user_id": user.id})


@shared_task
def run_external_scraper():
    """Run external apply scraper for users with global and per-user locking."""
    task_lock = redis_client.lock("global-external-scraper-task-lock", timeout=600)

    if not task_lock.acquire(blocking=False):
        logger.info("Another run_external_scraper task is already running. Aborting.")
        return

    logger.info("run_external_scraper started and acquired global lock.")

    try:
        users = list(User.objects.order_by("?")[:11])
        logger.info(f"External scraper users: {[u.username for u in users]}")

        max_threads = 10
        with ThreadPoolExecutor(max_workers=max_threads) as executor:
            futures = {executor.submit(safe_apply_external_jobs, user): user for user in users}

            for future in as_completed(futures):
                user = futures[future]
                try:
                    future.result()
                except Exception as e:
                    logger.error(f"Failed external apply for user {user.pk}: {e}")

    finally:
        task_lock.release()
        logger.info("External scraper global lock released.")


@shared_task
def report_frequency():
    """
    Check reporting frequency for each user and send report email
    if the threshold since last delivery has passed.
    """
    
    now = timezone.now()
    users = User.objects.all()

    for user in users:
        user_report = UserReports.objects.filter(user_id=user).first()
        if not user_report:
            continue  # no report config for this user

        delivered_on = user_report.delivered_on
        reporting_frequency = user_report.reporting_frequency
        
        # If no report was ever delivered
        if not delivered_on:
            user_report.is_pending = True
        else:
            time_diff = now - delivered_on

            if reporting_frequency == "daily" and time_diff >= timedelta(days=1):
                user_report.is_pending = True
            elif reporting_frequency == "weekly" and time_diff >= timedelta(weeks=1):
                user_report.is_pending = True
            elif reporting_frequency == "monthly" and time_diff >= timedelta(days=30):
                user_report.is_pending = True
            else:
                user_report.is_pending = False

        user_report.save()

        # If pending → generate and email report
        if user_report.is_pending:
            api_url = f"{os.getenv("Generate_REPORT")}{user.id}"
            
            response = requests.get(api_url, timeout=30)
            
            if response.status_code == 200:
                html_content = response.text
                text_content = strip_tags(html_content)
                logger.debug(f"Host User {settings.EMAIL_HOST} email host user {settings.EMAIL_HOST_USER}")
                email = EmailMultiAlternatives(
                    subject=f"HireOne {user_report.reporting_frequency} Report {user_report.report_type}",
                    body=text_content,
                    from_email=settings.EMAIL_HOST_USER,
                    to=[user.email],
                    

                )
            
                email.attach_alternative(html_content, "text/html")
                result = email.send(fail_silently=False)
                logger.info(f"Email send result: {result}")
                user_report.delivered_on = now
                user_report.is_pending = False
                user_report.save()
                logger.info(f"Report sent to {user.email}")
            else:
                logger.error(f"Failed to generate report for user {user.id}")


@shared_task
def change_report_frequency():
    """
    Just update is_pending based on frequency, no email sending.
    """
    now = timezone.now()
    users = User.objects.all()

    for user in users:
        user_report = UserReports.objects.filter(user_id=user).first()
        if not user_report:
            continue

        delivered_on = user_report.delivered_on
        frequency = user_report.reporting_frequency

        if not delivered_on:
            user_report.is_pending = True
        else:
            time_diff = now - delivered_on

            if frequency == "daily" and time_diff >= timedelta(days=1):
                user_report.is_pending = True
            elif frequency == "weekly" and time_diff >= timedelta(weeks=1):
                user_report.is_pending = True
            elif frequency == "monthly" and time_diff >= timedelta(days=30):
                user_report.is_pending = True
            else:
                user_report.is_pending = False

        user_report.save()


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