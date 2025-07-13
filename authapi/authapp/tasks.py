# import threading
# import time
# from django.contrib.auth.models import User
# from .scraper_jobs import apply_for_user_jobs
# from celery import shared_task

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

from concurrent.futures import ThreadPoolExecutor, as_completed
from django.contrib.auth.models import User
from .scraper_jobs import apply_for_user_jobs
from celery import shared_task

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
