from apps.linkedin.models import UserScraperLogs
from apps.profiles.models import UserDetails
from django.contrib.auth.models import User
import requests
from django.utils import timezone
from apps.core.logger import setup_logger
import os
import dotenv

dotenv.load_dotenv()

logger = setup_logger(__name__)


def _validate_user_prerequisites(user: User) -> bool:
    """
    Check that the user has required data (UserDetails + authorized LinkedIn account)
    before attempting to apply for jobs.
    Returns True if the user is ready, False otherwise.
    """
    if not UserDetails.objects.filter(user_id=user).exists():
        logger.warning("No UserDetails found — skipping", extra={"user_id": user.pk})
        return False

    linkedin_account = getattr(user, "userlinkedinaccountcredentials", None)
    if not linkedin_account or not linkedin_account.is_authorized:
        logger.error("Invalid LinkedIn credentials — skipping", extra={"user_id": user.pk})
        return False

    return True


def _call_flask_service(user: User, flask_url: str) -> dict:
    """
    POST the apply request to the Flask scraper service and return the parsed JSON.
    Raises requests.exceptions.RequestException on network failure.
    """
    payload = {"user_id": user.pk}
    response = requests.post(flask_url, json=payload)
    return response.status_code, response.json()


def _collect_job_errors(attempt_index: int, data: dict) -> list:
    """
    Parse the Flask response body and return a list of error entries for this attempt.
    """
    error_logs = []

    if data.get("results"):
        for job in data["results"]:
            if "error" in job:
                error_logs.append({
                    f"error_at_attempt_{attempt_index + 1}": job["error"],
                    "job_title": job.get("job_title"),
                })
    elif data:
        error_logs.append({
            f"error_at_attempt_{attempt_index + 1}": data.get("error"),
            "status": data.get("status"),
            "is_system_failure": data.get("is_system_failure"),
        })

    return error_logs


def apply_for_user_jobs(user: User):
    if not user:
        logger.error("apply_for_user_jobs called without a user object")
        return

    flask_url = os.getenv("EASY_APPLY_FLASK_URL")
    attempts = 1

    if not _validate_user_prerequisites(user):
        return

    linkedin_account = getattr(user, "userlinkedinaccountcredentials", None)
    log_entry = UserScraperLogs.objects.create(
        user_linkedin_account=linkedin_account,
        scraper_logs=[],
        number_of_retries=0,
    )

    error_logs = []

    for i in range(attempts):
        logger.info(f"Starting apply attempt #{i + 1}", extra={"user_id": user.pk})
        try:
            status_code, data = _call_flask_service(user, flask_url)

            if status_code == 200 and data and "results" in data:
                logger.info("Received results from Flask service", extra={"user_id": user.pk})
                attempt_errors = _collect_job_errors(i, data)
                error_logs.extend(attempt_errors)

                if not attempt_errors:
                    log_entry.scraper_logs = error_logs
                    log_entry.updated_at = timezone.now()
                    log_entry.number_of_retries = attempts
                    log_entry.save()
                    logger.info("Job application finished with no errors",
                                extra={"user_id": user.pk})
                    return

            elif data:
                error_logs.extend(_collect_job_errors(i, data))

        except requests.exceptions.RequestException as e:
            logger.warning(f"Connection to Flask scraper failed: {e}",
                           extra={"user_id": user.pk})
            error_logs.append({
                f"error_at_attempt_{i + 1}": "could not establish connection to scraper",
                "status": "Retry Scheduled",
                "is_system_failure": True,
            })
            log_entry.updated_at = timezone.now()
            log_entry.number_of_retries = i + 1
            log_entry.save()

        except Exception as e:
            logger.error(f"Unexpected error during apply attempt: {e}",
                         extra={"user_id": user.pk})
            error_logs.append({
                f"error_at_attempt_{i + 1}": str(e),
                "is_system_failure": True,
            })
            log_entry.updated_at = timezone.now()
            log_entry.number_of_retries = i + 1
            log_entry.save()

    log_entry.scraper_logs = error_logs
    log_entry.updated_at = timezone.now()
    log_entry.number_of_retries = attempts
    log_entry.save()
    logger.info("Job application finished with errors", extra={"user_id": user.pk})
