from .models import UserScraperLogs, UserDetails
from django.contrib.auth.models import User
import requests
from django.utils import timezone
from steel import Steel
from .report_service import send_login_error_email
from .logger import setup_logger
import os
import dotenv
dotenv.load_dotenv()


logger = setup_logger(__name__)

def apply_for_user_jobs(user : User):

    if not user:
        logger.error(f"apply_for_user_jobs no user object found for " , extra={"user_id": user.pk })
        return
    
    flask_url = os.getenv("EASY_APPLY_FLASK_URL")
    

    attempts = 1
    email_sent = False 
    # logger.info(f"apply_for_user_jobs Starting job application process for User ID: {user.pk} | Payload: {payload}")
    
    try:
        # Check for UserDetails existence
        if not UserDetails.objects.filter(user_id=user).exists():
            logger.warning(f"apply_for_user_jobs No UserDetails found for user_id={user.pk}.")
            return
        
        # Check for LinkedIn credentials
        linkedin_account = getattr(user, "userlinkedinaccountcredentials", None)
        if not linkedin_account or not linkedin_account.is_authorized:
            logger.error(f"apply_for_user_jobs Invalid linkedin account credentials for {user.pk}")
            return 
        
        # Create empty log entry
        log_entry = UserScraperLogs.objects.create(
            user_linkedin_account=linkedin_account,
            scraper_logs=[],
            number_of_retries=0,
        )

        error_logs = []
        for i in range(attempts):
            try:
                error_flag = 0
                logger.info(f"apply_for_user_jobs Starting job for user {user.username} Attempt #{i+1}...")
                
                # client = Steel(steel_api_key=os.getenv("STEEL_API_KEY"))
                # session = client.sessions.create( proxy_url=f"http://{os.getenv('PROXY_USERNAME')}:{os.getenv('PROXY_PASSWORD')}@{os.getenv('PROXY_HOST')}:{os.getenv('PROXY_PORT')}",
                #     solve_captcha=True) 
                # logger.info(f"Created Steel session: {session.id}")
            
                # steel_ws = (
                #             f"wss://connect.steel.dev"
                #             f"?apiKey={os.getenv('STEEL_API_KEY')}"
                #             f"&sessionId={session.id}"  # or pass session.id from above
                #         )
                
                payload = {"user_id": user.pk }# , "steel_ws": steel_ws}

                response = requests.post(flask_url, json=payload)
             
                data = response.json()
                if response.status_code == 200 and data and "results" in data:
                    logger.info("Successfully Get the code ")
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
                        logger.info(f"apply_for_user_jobs Finished job for {user.username} with no errors")
                        return   

                elif data:
                    status = data["status"]
                    error = data["error"]
                    is_system_failure = data["is_system_failure"]
                    error_logs.append({f"error_at_attempt_{i+1}": error, "status": status, "is_system_failure": is_system_failure})

                    if not email_sent and is_system_failure is False:
                        # send_login_error_email(user.email, error)
                        email_sent = True

            except requests.exceptions.RequestException as e:
                error_logs.append({f"error_at_attempt_{i+1}": "could not establish connection to scraper", "status": "Retry Scheduled", "is_system_failure" : True})
                log_entry.updated_at = timezone.now()
                log_entry.number_of_retries = i + 1
                log_entry.save()
                
            except Exception as e:
                error_logs.append({f"error_at_attempt_{i+1}": str(e), "is_system_failure": True})
                log_entry.updated_at = timezone.now()
                log_entry.number_of_retries = i + 1
                log_entry.save()
            

        log_entry.scraper_logs = error_logs
        log_entry.updated_at = timezone.now()
        log_entry.number_of_retries = attempts
        log_entry.save()

        # send_login_error_email(user.email, error_logs)
        logger.info(f"apply_for_user_jobs Finished job for {user.username} with errors")
        return

    except Exception as e:
        logger.error(f"apply_for_user_jobs Failed for user {user.pk}: {e}")


def apply_external_jobs(user: User):

    if not user:
        logger.error(f"apply_external_jobs no user object found", extra={"user_id": user.pk})
        return

    flask_url = os.getenv("EXTERNAL_APPLY_FLASK_URL")

    attempts = 1
    email_sent = False

    try:
        if not UserDetails.objects.filter(user_id=user).exists():
            logger.warning(f"apply_external_jobs No UserDetails found for user_id={user.pk}.")
            return

        log_entry = UserScraperLogs.objects.create(
            user=user,
            scraper_logs=[],
            number_of_retries=0,
        )

        error_logs = []
        for i in range(attempts):
            try:
                error_flag = 0
                logger.info(f"apply_external_jobs Starting job for user {user.username} Attempt #{i+1}...")

                payload = {"user_id": user.pk}

                response = requests.post(flask_url, json=payload)

                data = response.json()
                if response.status_code == 200 and data and "results" in data:
                    logger.info("apply_external_jobs Successfully got the response")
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
                        logger.info(f"apply_external_jobs Finished job for {user.username} with no errors")
                        return

                elif data:
                    status = data["status"]
                    error = data["error"]
                    is_system_failure = data["is_system_failure"]
                    error_logs.append({f"error_at_attempt_{i+1}": error, "status": status, "is_system_failure": is_system_failure})

                    if not email_sent and is_system_failure is False:
                        email_sent = True

            except requests.exceptions.RequestException as e:
                error_logs.append({f"error_at_attempt_{i+1}": "could not establish connection to scraper", "status": "Retry Scheduled", "is_system_failure": True})
                log_entry.updated_at = timezone.now()
                log_entry.number_of_retries = i + 1
                log_entry.save()

            except Exception as e:
                error_logs.append({f"error_at_attempt_{i+1}": str(e), "is_system_failure": True})
                log_entry.updated_at = timezone.now()
                log_entry.number_of_retries = i + 1
                log_entry.save()

        log_entry.scraper_logs = error_logs
        log_entry.updated_at = timezone.now()
        log_entry.number_of_retries = attempts
        log_entry.save()

        logger.info(f"apply_external_jobs Finished job for {user.username} with errors")
        return

    except Exception as e:
        logger.error(f"apply_external_jobs Failed for user {user.pk}: {e}")