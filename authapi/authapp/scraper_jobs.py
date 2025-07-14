from .models import UserLinkedInAccountCredentials, UserScraperLogs
from django.contrib.auth.models import User
import requests
from django.utils import timezone
from .utils import send_login_error_email

def format_error_logs_for_email(error_logs):
    """
    Convert the list of error log dicts into an HTML unordered list
    """
    if not error_logs:
        return "No details available."

    html = '<ul style="padding-left: 20px; font-size: 15px;">'
    for entry in error_logs:
        for key, value in entry.items():
            html += f'<li><strong>{key}</strong>: {value}</li>'
    html += '</ul>'
    return html

def apply_for_user_jobs(user : User):
    if not user:
        print(f"❌ No user object found for {user.pk}")
        return None
    flask_url = "http://127.0.0.1:5000/easy-apply"
    payload = {"user_id": user.pk}
    attempts = 3
    email_sent = False 
    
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
                error_flag = 0
                print(f"👤 Starting job for user {user.username} Attempt #{i+1}...")
                response = requests.post(flask_url, json=payload)
                data = response.json()
                if response.status_code == 200 and data and "results" in data:
                    for job in data["results"]:
                        if "error" in job:
                            error_logs.append({
                                f"error_at_attempt_{i+1}": job["error"],
                                "job_title": job.get("job_title")
                            })
                            error_flag += 1
                    
                    if error_flag == 0:
                        log_entry.scraper_logs = error_logs
                        log_entry.updated_at = timezone.now()
                        log_entry.number_of_retries = attempts
                        log_entry.save()
                        print(f"✅ Finished job for {user.username} with no errors")
                        return   

                elif data:
                    status = data["status"]
                    error = data["error"]
                    is_system_failure = data["is_system_failure"]
                    error_logs.append({f"error_at_attempt_{i+1}": error, "status": status, "is_system_failure": is_system_failure})

                    if not email_sent and is_system_failure == False:
                        send_login_error_email(user.email, error)
                        email_sent = True

            except Exception as e:
                error_logs.append({f"error_at_attempt_{i+1}": str(e), "is_system_failure": False})

        log_entry.scraper_logs = error_logs
        log_entry.updated_at = timezone.now()
        log_entry.number_of_retries = attempts
        log_entry.save()

        send_login_error_email(error_logs)
        print(f"✅ Finished job for {user.username} with errors")
        return

    except Exception as e:
        print(f"[Error] Failed for user {user.pk}: {e}")