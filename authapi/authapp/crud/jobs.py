from ..models import UserJobs, JobStatus, UserPreferences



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
        return False, "Invalid response format."

    
    jobs_saved = 0
    for result in results:
        jobs_data = result.get("jobs", {}).get("data", {}).get("jobs", [])
        for job in jobs_data:
            job_url = job.get("job_url", "")

            if not job_url:
                continue

            if UserJobs.objects.filter(user_id=user_id, job_url=job_url).exists():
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
                    user_jobs.status = "direct apply"
                else:
                    user_jobs.status = JobStatus.IN_PROGRESS
                user_jobs.save()
                jobs_saved += 1
            except Exception as e:
                print(f"Failed to save job {job_url}: {e}")

    return True, f"{jobs_saved} jobs saved for user {user_id}."


def get_jobs_tiltes(user_id):
    """
    accept user_id  and return a list of jobs tiltes and locations
    form the user referecen model
    the jobs tiles  as list job from user perferences model
    """
    try:
        user_preferences = UserPreferences.objects.get(user_id=user_id)
        job_titles = user_preferences.job_titles
        job_locations = user_preferences.job_locations
        has_jobs = bool(job_titles)
        has_locations = bool(job_locations)
        return job_titles, job_locations, has_jobs, has_locations
    except UserPreferences.DoesNotExist:
        return [], [], False, False