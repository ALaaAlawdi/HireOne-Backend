from celery import shared_task
import os
import requests
from django.contrib.auth.models import User
from .utils import get_jobs_tiltes, get_and_save_user_jobs
from threading import Thread
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from .scraper_jobs import apply_for_user_jobs
from redis import Redis
from django.db import connections
from django.db import connection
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


# @shared_task
def run_single_scraper():
    """Run the job application scraper for all users with global & per-user locking."""
    task_lock = redis_client.lock("global-scraper-task-lock", timeout=600)

    if not task_lock.acquire(blocking=False):
        print("⛔ Another run_single_scraper task is already running. Aborting.")
        return

    print("🚀 run_single_scraper started and acquired global lock.")

    try:
        users = list(User.objects.all())
        max_threads = 3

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
