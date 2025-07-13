from celery import shared_task
import os
import requests
from django.contrib.auth.models import User
from .utils import get_jobs_tiltes, get_and_save_user_jobs
from concurrent.futures import ThreadPoolExecutor, as_completed
from .scraper_jobs import apply_for_user_jobs
from threading import Thread
import time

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
@shared_task
def run_single_scraper():
    users = User.objects.all()

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(apply_for_user_jobs, user) for user in users]

        for future in as_completed(futures):
            try:
                result = future.result()  # If your function returns anything
                print("✅ Job done:", result)
            except Exception as e:
                print("❌ Error in thread:", e)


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
