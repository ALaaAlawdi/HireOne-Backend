from ..models import UserJobs, JobStatus, UserPreferences
from ..logger import setup_logger


logger = setup_logger(__name__)


def save_jobs_from_response(user, jobs):  # ← Changed from user_id to user
    """
    Save jobs from the given response (list or dict) into the UserJobs table for the given user.
    
    Args:
        user_id: User ID

        jobs: List or dict of job data
    """
    logger.info(f"jobs list type {type(jobs)}")
    
    # Normalize input
    if isinstance(jobs, dict) and "jobs" in jobs:
        jobs_list = jobs["jobs"]
    elif isinstance(jobs, list):
        jobs_list = jobs
    else:
        logger.error("save_jobs_from_response: Unexpected jobs format")
        return False, "Invalid jobs format"

    jobs_saved = 0
    jobs_skipped = 0

    for job in jobs_list:
        if not isinstance(job, dict):
            logger.warning(f"save_jobs_from_response skipped non-dict job entry: {job}")
            jobs_skipped += 1
            continue

        job_url = job.get("job_url", "").strip()
        if not job_url:
            logger.error("save_jobs_from_response no job_url found")
            jobs_skipped += 1
            continue

        # Check for duplicates
        if UserJobs.objects.filter(user_id=user, job_url=job_url).exists():  # ← Changed user_id to user
            logger.warning(f"save_jobs_from_response duplicate job skipped: {job_url}")
            jobs_skipped += 1
            continue

        try:
            user_jobs = UserJobs(
                user_id=user,  # ← Changed from user_id to user
                job_title=job.get("job_title", "").strip(),
                company_name=job.get("company") or job.get("company_name", ""),
                company_url=job.get("company_url", "").strip(),
                location=job.get("location", "").strip(),
                job_url=job_url,
                apply_url=job.get("apply_url", "").strip(),
                work_type=job.get("work_type") or "unknown",
                posted_at=job.get("posted_at", "").strip(),
                salary=job.get("salary") or "",
                description=job.get("description", "").strip(),
                is_easy_apply=job.get("is_easy_apply", True),
                created_at=job.get("created_at", "").strip(),
            )

            # Set status based on easy apply
            if user_jobs.is_easy_apply:
                user_jobs.status = JobStatus.IN_PROGRESS
            else:
                user_jobs.status = JobStatus.DIRECT_APPLY

            user_jobs.save()
            jobs_saved += 1
            logger.info(f"save_jobs_from_response: saved job {job_url}")

        except Exception as e:
            logger.error(f"save_jobs_from_response: failed to save job {job_url}: {e}")
            jobs_skipped += 1

    message = f"{jobs_saved} jobs saved for user {user.id}, {jobs_skipped} skipped"
    logger.info(f"save_jobs_from_response: {message}")

    return True, message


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
        
        user_preferences = UserPreferences.objects.filter(user_id=user_id).first()
        if not user_preferences:
            logger.error(f"get_jobs_tiltes No user Perferences found for this user",extra={"user_id": user_id})
            return [], [], False, False
        
        job_titles = user_preferences.job_titles
        job_locations = user_preferences.job_locations
        has_jobs = bool(job_titles)
        has_locations = bool(job_locations)
        return job_titles, job_locations, has_jobs, has_locations
    except UserPreferences.DoesNotExist:
        logger.exception(f"get_jobs_tiltes No user Perferences found for this user",extra={"user_id": user_id})
        return [], [], False, False