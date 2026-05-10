from .models import UserJobs, JobStatus
from apps.profiles.models import UserPreferences
from apps.core.logger import setup_logger

logger = setup_logger(__name__)


def save_jobs_from_response(user, jobs):
    """
    Bulk-save jobs into UserJobs for the given user.
    Does a single duplicate-check query and a single bulk_create — no per-job DB hits.
    """
    if isinstance(jobs, dict) and "jobs" in jobs:
        jobs_list = jobs["jobs"]
    elif isinstance(jobs, list):
        jobs_list = jobs
    else:
        logger.error("save_jobs_from_response: Unexpected jobs format")
        return False, "Invalid jobs format"

    def _s(val, max_len=255):
        return (str(val).strip() if val else "")[:max_len]

    # ── Deduplicate the incoming list by job_url ───────────────────────────────
    seen_in_batch = set()
    valid_jobs = []
    for job in jobs_list:
        if not isinstance(job, dict):
            continue
        url = job.get("job_url", "").strip()
        if not url or url in seen_in_batch:
            continue
        seen_in_batch.add(url)
        valid_jobs.append(job)

    if not valid_jobs:
        return True, f"0 jobs saved for user {user.id}, 0 skipped"

    # ── One query: fetch all URLs this user already has ───────────────────────
    existing_urls = set(
        UserJobs.objects.filter(user_id=user, job_url__in=seen_in_batch)
        .values_list("job_url", flat=True)
    )

    # ── Build ORM objects for new jobs only ───────────────────────────────────
    to_create = []
    skipped = 0
    for job in valid_jobs:
        url = job.get("job_url", "").strip()
        if url in existing_urls:
            logger.warning(f"save_jobs_from_response duplicate job skipped: {url}")
            skipped += 1
            continue

        is_easy = job.get("is_easy_apply", True)
        obj = UserJobs(
            user_id=user,
            job_title=_s(job.get("job_title")),
            company_name=_s(job.get("company") or job.get("company_name")),
            company_url=_s(job.get("company_url"), 500),
            location=_s(job.get("location")),
            job_url=_s(url, 500),
            apply_url=_s(job.get("apply_url"), 500),
            work_type=_s(job.get("work_type") or "unknown"),
            posted_at=_s(job.get("posted_at")),
            posted_raw=_s(job.get("posted_raw")),
            salary=_s(job.get("salary")),
            description=job.get("description", "").strip(),
            is_easy_apply=is_easy,
            status=JobStatus.IN_PROGRESS if is_easy else JobStatus.DIRECT_APPLY,
        )
        to_create.append(obj)

    # ── Single bulk insert ─────────────────────────────────────────────────────
    if to_create:
        UserJobs.objects.bulk_create(to_create, ignore_conflicts=True)

    saved = len(to_create)
    message = f"{saved} jobs saved for user {user.id}, {skipped} skipped"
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
