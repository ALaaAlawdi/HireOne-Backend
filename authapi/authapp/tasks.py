from celery import shared_task
import os
import requests
from django.contrib.auth.models import User
from .utils import get_jobs_tiltes, get_and_save_user_jobs
from threading import Thread
import time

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
