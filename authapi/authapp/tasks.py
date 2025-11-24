from celery import shared_task
from django.contrib.auth.models import User
from .models import UserApplyTurn,UserReports 
from .views import GenerateReportView
from .utils import get_and_save_user_jobs
from .crud.jobs import get_jobs_tiltes
from django.utils import timezone
from datetime import timedelta
from threading import Thread
from django.conf import settings
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from .scraper_jobs import apply_for_user_jobs
from redis import Redis
from django.core.mail import EmailMessage
import requests
import os
import dotenv

dotenv.load_dotenv()

# Connect to Redis
redis_client = Redis(host='localhost', port=6379, db=0)


@shared_task
def run_job_search_for_all_users():
    #Get all the Users
    users = User.objects.all()

    #Start a loop over the users
    for user in users:
        print(user , "User running procssing")
        #Get User Details to send
        job_titles, jobs_locations , job_tilte , job_loc = get_jobs_tiltes(user)
        if not job_tilte or not job_loc:
            print("No Titles and locations for user: ", user.email)
            continue

        # Apply For user Jobs In Thread
        Thread(target=get_and_save_user_jobs, args=(job_titles, jobs_locations, user)).start()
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
        user_ids_to_replace = []
        for user in users:
            print(f"User to be processed: {user.pk} - {user.username}")
            user_turns, created = UserApplyTurn.objects.get_or_create(user=user)
            if user_turns.remaining_turns <= 0:
                print(f"⛔ Skipping user {user.pk} - {user.username}: No remaining turns.")
                users.pop(users.index(user))
                user_ids_to_replace.append(user.pk)
                continue
            else:
                user_turns.remaining_turns -= 1
                user_turns.save()
                print(f"✅ User {user.pk} - {user.username}: {user_turns.remaining_turns} turns left.")
        # Replace skipped users with new ones
        for user_id in user_ids_to_replace:
            replaced_turn = (
                UserApplyTurn.objects
                .filter(remaining_turns__gt=0)
                .exclude(user_id__in=[u.id for u in users])
                .exclude(user_id=user_id)
                .select_related("user")
                .order_by("?")
                .first()
            )
            replaced_user = replaced_turn.user if replaced_turn else None

            if replaced_user:
                users.append(replaced_user)
                print(f"🔄 Replaced with user {replaced_user.pk} - {replaced_user.username}")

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


@shared_task
def reset_user_apply_turns():
    """Reset the remaining turns for all users every 24 hours."""
    users = UserApplyTurn.objects.all()
    for user_turn in users:
        user_turn.remaining_turns = 2
        user_turn.last_reset = timezone.now()
        user_turn.save()
        print(f"🔄 Reset turns for user {user_turn.user.username} to 2.")


# @shared_task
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

            email = EmailMessage(
                subject=f"HireOne {user_report.reporting_frequency} Report {user_report.report_type}",
                body=response.text,
                to=[user.email],  # or your static email
                from_email=settings.EMAIL_HOST_USER,
            )
            email.content_subtype = "html"
            email.send(fail_silently=False)
            user_report.delivered_on = now
            user_report.is_pending = False
            user_report.save()

# @shared_task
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