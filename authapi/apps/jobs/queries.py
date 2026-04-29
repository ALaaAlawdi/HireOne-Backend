from .models import UserJobs, JobStatus
from apps.profiles.models import UserPreferences
from apps.core.logger import setup_logger

logger = setup_logger(__name__)


def save_jobs_from_response(user, jobs):
    """
    Save jobs from the given response (list or dict) into the UserJobs table for the given user.
    """
    logger.info(f"jobs list type {type(jobs)}")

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

        if UserJobs.objects.filter(user_id=user, job_url=job_url).exists():
            logger.warning(f"save_jobs_from_response duplicate job skipped: {job_url}")
            jobs_skipped += 1
            continue

        try:
            def _s(val, max_len=255):
                return (str(val).strip() if val else "")[:max_len]

            user_jobs = UserJobs(
                user_id=user,
                job_title=_s(job.get("job_title")),
                company_name=_s(job.get("company") or job.get("company_name")),
                company_url=_s(job.get("company_url"), 500),
                location=_s(job.get("location")),
                job_url=_s(job_url, 500),
                apply_url=_s(job.get("apply_url"), 500),
                work_type=_s(job.get("work_type") or "unknown"),
                posted_at=_s(job.get("posted_at")),
                posted_raw=_s(job.get("posted_raw")),
                salary=_s(job.get("salary")),
                description=job.get("description", "").strip(),
                is_easy_apply=job.get("is_easy_apply", True),
            )
            user_jobs.status = JobStatus.IN_PROGRESS if user_jobs.is_easy_apply else JobStatus.DIRECT_APPLY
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
    Return (job_titles, job_locations, has_jobs, has_locations) from user preferences.
    """
    if not user_id:
        logger.error("get_jobs_tiltes no user id exists")
        return [], [], False, False

    try:
        user_preferences = UserPreferences.objects.filter(user_id=user_id).first()
        if not user_preferences:
            logger.error("get_jobs_tiltes No user Preferences found", extra={"user_id": user_id})
            return [], [], False, False

        job_titles = user_preferences.job_titles
        job_locations = user_preferences.job_locations
        return job_titles, job_locations, bool(job_titles), bool(job_locations)
    except UserPreferences.DoesNotExist:
        logger.exception("get_jobs_tiltes No user Preferences found", extra={"user_id": user_id})
        return [], [], False, False
