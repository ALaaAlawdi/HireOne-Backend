from .models import UserLinkedInAccountCredentials, UserScraperLogs
from django.contrib.auth.models import User
import requests
from django.utils import timezone

def apply_for_user_jobs(user : User):
    if not user:
        print(f"❌ No user object found for {user.pk}")
        return None
    flask_url = "http://127.0.0.1:5000/easy-apply"
    payload = {"user_id": user.pk}
    attempts = 3
    try:
        linkedin_account = UserLinkedInAccountCredentials.objects.filter(user_id=user).first()
        if not linkedin_account:
            print(f"❌ No LinkedIn account for {user.username}")
            return None
        log_entry = UserScraperLogs.objects.create(
            user_linkedin_account=linkedin_account,
            scraper_logs=[],
            number_of_retries=0,
        )

        error_logs = []
        for i in range(attempts):
            try:
                no_error_flag = 0
                print(f"👤 Starting job for user {user.username} Attempt #{i+1}...")
                response = requests.post(flask_url, json=payload)
                data = response.json()
                if response.status_code == 200 and "results" in data:
                    for job in data["results"]:
                        if "error" in job:
                            error_logs.append({
                                f"error_at_attempt_{i+1}": job["error"],
                                "job_title": job.get("job_title")
                            })
                            no_error_flag += 1
                    
                        if no_error_flag > 0:
                            log_entry.scraper_logs = error_logs
                            log_entry.updated_at = timezone.now()
                            log_entry.number_of_retries = attempts
                            log_entry.save()
                            print(f"✅ Finished job for {user.username} in inner block")
                            return   

                else:
                    error_logs.append({f"error_at_attempt_{i+1}": data.get("error", "Unknown error")})
            except Exception as e:
                error_logs.append({f"error_at_attempt_{i+1}": str(e)})

        log_entry.scraper_logs = error_logs
        log_entry.updated_at = timezone.now()
        log_entry.number_of_retries = attempts
        log_entry.save()
        print(f"✅ Finished job for {user.username} in the outer block")
        return

    except Exception as e:
        print(f"[Error] Failed for user {user.pk}: {e}")