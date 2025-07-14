from celery import shared_task
from django.contrib.auth.models import User
from .utils import get_jobs_tiltes, get_and_save_user_jobs
from concurrent.futures import ThreadPoolExecutor, as_completed
from .scraper_jobs import apply_for_user_jobs
from threading import Thread
from redis import Redis
import time

# Connect to Redis
redis_client = Redis(host='localhost', port=6379, db=0)

def safe_apply_for_user_jobs(user):
    user_id = user.pk
    user_lock = redis_client.lock(f"user-lock:{user_id}", timeout=300)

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
    # GLOBAL LOCK to prevent concurrent task execution
    task_lock = redis_client.lock("global-scraper-task-lock", timeout=600)

    if not task_lock.acquire(blocking=False):
        print("⛔ Another run_single_scraper task is already running. Aborting this one.")
        return

    print("🚀 run_single_scraper started and acquired global lock.")

    try:
        users = list(User.objects.all())
        max_threads = 10

        with ThreadPoolExecutor(max_workers=max_threads) as executor:
            future_to_user = {executor.submit(safe_apply_for_user_jobs, user): user for user in users}

            for future in as_completed(future_to_user):
                user = future_to_user[future]
                try:
                    future.result()
                except Exception as e:
                    print(f"[Error] Failed to process user {user.pk}: {e}")

    finally:
        task_lock.release()
        print("✅ Global task lock released. Task complete.")

@shared_task
def run_job_search_for_all_users():
    #Get all the Users
    users = User.objects.all()

    #Start a loop over the users
    for user in users:
    
        #Get User Details to send
        job_titles, jobs_locations , job_tilte , job_loc = get_jobs_tiltes(user)
        if not job_tilte or not job_loc:
            print("No Titles and locations for user: ", user.email)
            continue

        # Apply For user Jobs In Thread
        Thread(target=get_and_save_user_jobs, args=(job_titles, jobs_locations, user)).start()
        time.sleep(30) 


# # Max 10 threads at a time
# semaphore = threading.Semaphore(10)

# @shared_task
# def run_single_scraper():
#     def thread_wrapper(user):
#         with semaphore:
#             apply_for_user_jobs(user)
#     users = User.objects.all()

#     threads = []
#     for user in users:
#         t = threading.Thread(target=thread_wrapper, args=(user,)).start()
#         threads.append(t)

#     # Wait for all threads to complete
#     for t in threads:
#         t.join()
