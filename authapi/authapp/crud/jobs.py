from ..models import UserJobs, JobStatus, UserPreferences
from ..logger import setup_logger


logger = setup_logger(__name__)

def save_jobs_from_response(user_id, response, is_easy_apply="true"):
    """
    Save jobs from the given response (list or dict) into the UserJobs table for the given user_id.
    """
    # Accept both list and dict
    if isinstance(response, list):
        results = response
    elif isinstance(response, dict):
        results = response.get("results", [])
    else:
        logger.error(f"save_jobs_from_response Invalid response format")
        return False, "Invalid response format."
    
    jobs_saved = 0
    for result in results:
        jobs_data = result.get("jobs", {}).get("data", {}).get("jobs", [])
        for job in jobs_data:
            job_url = job.get("job_url", "")

            if not job_url:
                logger.error(f"save_jobs_from_response no job_url found")
                continue

            if UserJobs.objects.filter(user_id=user_id, job_url=job_url).exists():
                logger.warning(f"save_jobs_from_response Duplicates jobs found")
                continue  # skip duplicates

            try:
                user_jobs = UserJobs.objects.create(
                    user_id=user_id,
                    job_title=job.get("job_title", ""),
                    company_name=job.get("company", ""),
                    company_url=job.get("company_url", ""),
                    location=job.get("location", ""),
                    job_url=job_url,
                    apply_url=job.get("apply_url", ""),
                    work_type=job.get("work_type") or "unknown",
                    posted_at=job.get("posted_at", ""),
                    salary=job.get("salary") or "",
                    description=job.get("description", ""),
                    is_easy_apply=job.get("is_easy_apply", is_easy_apply),
                    created_at=job.get("created_at", ""),
                    
                )

                if user_jobs.is_easy_apply is False:
                    user_jobs.status = JobStatus.DIRECT_APPLY
                else:
                    user_jobs.status = JobStatus.IN_PROGRESS
                user_jobs.save()
                jobs_saved += 1
            except Exception as e:
                logger.error(f"Failed to save job {job_url}: {e}")

    logger.info(f"save_jobs_from_response Jobs saved for the user {user_id}")
    return True, f"{jobs_saved} jobs saved for user {user_id}."


def get_jobs_tiltes(user_id):
    """
    accept user_id  and return a list of jobs tiltes and locations
    form the user referecen model
    the jobs tiles  as list job from user perferences model
    """
    if not user_id:
        logger.error(f"get_jobs_tiltes no user id  exsit")
        return [], [], False, False

    try:
        user_preferences = UserPreferences.objects.get(user_id=user_id)
        job_titles = user_preferences.job_titles
        job_locations = user_preferences.job_locations
        has_jobs = bool(job_titles)
        has_locations = bool(job_locations)
        return job_titles, job_locations, has_jobs, has_locations
    except UserPreferences.DoesNotExist:
        logger.exception(f"get_jobs_tiltes No user Perferences found for this user",extra={"user_id": user_id})
        return [], [], False, False