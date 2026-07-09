"""
External job application via Smooth.sh agent.

Django-native replacement for the standalone Flask smooth_agent.py.
Called by the `run_smooth_apply_for_user` Celery task.
"""

import logging
import re
import time
from pathlib import Path

import requests as http_requests
from django.conf import settings
from django.utils import timezone

from apps.jobs.models import UserJobs, JobStatus
from apps.linkedin.models import SmoothAccount
from apps.profiles.models import (
    UserFiles, UserDetails, UserExperience, UserEducation,
    UserCertifications, UserCommonQuestions, UserPreferences,
)

logger = logging.getLogger(__name__)


# Maximum external job applications per user per calendar day
DAILY_APPLY_LIMIT = 5

STATUS_MAP = {
    "submitted":       JobStatus.APPLIED,
    "failed":          JobStatus.Retry_Scheduled,
    "retry_scheduled": JobStatus.Retry_Scheduled,
}

RESPONSE_MODEL = {
    "status": {
        "type": "string",
        "enum": ["submitted", "failed", "retry_scheduled"],
        "description": "Final outcome of the job application",
    },
    "confirmation_number": {
        "type": "string",
        "description": "Application reference or confirmation number if shown, else empty string",
    },
    "notes": {
        "type": "string",
        "description": "Any important notes about what happened during the application",
    },
}


def _applied_today_count(user) -> int:
    """Return how many external jobs this user has already applied to today."""
    today = timezone.now().date()
    return UserJobs.objects.filter(
        user_id=user,
        is_easy_apply=False,
        status="applied",
        updated_at__date=today,
    ).count()


def _get_external_jobs(user, limit: int) -> list:
    """
    Return up to `limit` pending external jobs for the user.
    Excludes jobs that are already applied or closed.
    """
    skip = {"applied", "Closed", "Close"}
    return list(
        UserJobs.objects.filter(user_id=user, is_easy_apply=False)
        .exclude(status__in=skip)[:limit]
    )


def _get_resume_path(user) -> Path:
    """Resolve the full local path of the user's resume from the DB."""
    user_file = UserFiles.objects.filter(user_id=user).first()
    if not user_file:
        raise FileNotFoundError(f"No resume on file for user {user.pk}")
    # resumePath may be stored with a leading slash (e.g. "/media/user_14/cv.pdf").
    # Stripping it prevents Path from treating it as an absolute path on Windows,
    # which would discard BASE_DIR and resolve to the drive root instead.
    relative = user_file.resumePath.lstrip("/\\")
    return Path(settings.BASE_DIR) / relative


def _build_profile_prompt(user) -> str:
    """
    Build a plain-text candidate profile from all DB models for one user.
    Passed directly into the Smooth prompt — no RAG needed.
    """
    lines = [f"CANDIDATE EMAIL: {user.email}"]

    details = UserDetails.objects.filter(user_id=user).first()
    if details:
        name = f"{details.first_name or ''} {details.last_name or ''}".strip()
        if name:
            lines.append(f"FULL NAME: {name}")
        if details.position:
            lines.append(f"CURRENT POSITION: {details.position}")
        if details.mobile_number:
            lines.append(f"PHONE: {details.country_code or ''}{details.mobile_number}".strip())
        if details.location:
            lines.append(f"LOCATION: {details.location}")
        if details.nationality:
            lines.append(f"NATIONALITY: {details.nationality}")
        if details.user_skills:
            skills = details.user_skills if isinstance(details.user_skills, list) else [details.user_skills]
            lines.append(f"SKILLS: {', '.join(str(s) for s in skills)}")

    prefs = UserPreferences.objects.filter(user_id=user).first()
    if prefs:
        if prefs.summary:
            lines.append(f"\nPROFESSIONAL SUMMARY:\n{prefs.summary}")
        if prefs.cover_letter:
            lines.append(f"\nCOVER LETTER:\n{prefs.cover_letter}")

    experiences = UserExperience.objects.filter(user_id=user).order_by("-start_date")
    if experiences.exists():
        lines.append("\nWORK EXPERIENCE:")
        for exp in experiences:
            period = f"{exp.start_date or ''} – {exp.end_date or 'Present'}".strip(" –")
            lines.append(f"  • {exp.title} at {exp.company} ({period})")
            if exp.description:
                lines.append(f"    {exp.description.strip()}")

    educations = UserEducation.objects.filter(user_id=user).order_by("-start_date")
    if educations.exists():
        lines.append("\nEDUCATION:")
        for edu in educations:
            period = f"{edu.start_date or ''} – {edu.end_date or ''}".strip(" –")
            grade = f", Grade: {edu.grade}" if edu.grade else ""
            lines.append(f"  • {edu.major} — {edu.institute} ({period}{grade})")

    certs = UserCertifications.objects.filter(user_id=user)
    if certs.exists():
        lines.append("\nCERTIFICATIONS:")
        for c in certs:
            lines.append(f"  • {c.ceritification_name}")

    cq = UserCommonQuestions.objects.filter(user=user).first()
    if cq:
        lines.append("\nCOMMON QUESTIONS:")
        if cq.expected_salary:
            lines.append(f"  Expected salary: {cq.expected_salary}")
        if cq.current_salary:
            lines.append(f"  Current salary:  {cq.current_salary}")
        if cq.relocate:
            lines.append(f"  Willing to relocate: {cq.relocate}")
        if cq.experience_count:
            lines.append(f"  Years of experience: {cq.experience_count}")
        if cq.english_level:
            lines.append(f"  English level: {cq.english_level}")
        if cq.bachelor_completed:
            lines.append(f"  Bachelor completed: {cq.bachelor_completed}")

    return "\n".join(lines)


def _apply_to_job(job_url: str, resume_path: Path, api_key: str, profile_prompt: str) -> dict:
    """
    Run a Smooth agent to submit one external job application.

    Returns:
        {"status": "submitted"|"failed", "url": job_url}
    """
    from smooth import SmoothClient

    client = SmoothClient(api_key=api_key)

    with open(resume_path, "rb") as f:
        upload = client.upload_file(f, purpose="resume PDF for job application")
    file_id = upload.id
    logger.debug(f"Resume uploaded — file ID: {file_id}")

    domain = job_url.split("/")[2]
    task_prompt = f"""
You are an expert job application specialist with years of experience completing
online job applications across all major ATS platforms (Workday, Greenhouse, Lever,
iCIMS, Taleo, BambooHR, SmartRecruiters, and custom portals).

Your mission: Successfully submit a complete job application for the candidate below.
Use ONLY the candidate information provided — do not invent or guess any details.
If a field is required but not provided, leave it blank or skip it.

═══════════════════════════════════════
TARGET JOB URL
═══════════════════════════════════════
{job_url}

═══════════════════════════════════════
CANDIDATE PROFILE
═══════════════════════════════════════
{profile_prompt}

═══════════════════════════════════════
INSTRUCTIONS
═══════════════════════════════════════
1. Navigate to the job URL.
2. Fill every required field using the candidate profile above.
3. Upload the attached resume file when prompted.
4. Submit the application.
5. Capture any confirmation number shown after submission.

═══════════════════════════════════════
FINAL REPORT
═══════════════════════════════════════
End your response with one of:
  STATUS: submitted             — application fully submitted with confirmation
  STATUS: failed                — could not complete, explain why
  STATUS: retry_scheduled       — blocked by something temporary, explain what
"""

    task = client.run(
        task_prompt,
        url=job_url,
        files=[file_id],
        response_model=RESPONSE_MODEL,
        max_steps=64,
        stealth_mode=True,
        use_captcha_solver=True,
        use_adblock=True,
        enable_recording=True,
        allowed_urls=[f"https://*{domain}/*"],
    )

    live_url = task.live_url()
    if live_url:
        logger.info(f"Smooth live view: {live_url}")

    task_result = task.result()

    if task_result.status == "done":
        output = task_result.output or {}
        logger.info(
            f"Smooth result — status: {output.get('status')} "
            f"confirmation: {output.get('confirmation_number', '-')}"
        )
        return {"status": output.get("status", "submitted"), "url": job_url}
    else:
        recording = task.recording_url(timeout=15)
        logger.warning(f"Smooth task ended with status: {task_result.status}. Recording: {recording}")
        return {"status": "failed", "url": job_url}


def apply_external_jobs_for_user(user) -> list:
    """
    Main entry point called by the Celery task.

    Fetches all pending external jobs for the user, applies to each one via
    the Smooth agent using the user's personal API key, and updates job status
    in the database.

    Returns:
        List of result dicts: [{"job_id", "job_title", "status"}, ...]

    Raises:
        RuntimeError: if no Smooth API key is stored for this user yet.
        FileNotFoundError: if the user has no resume on file.
    """
    smooth_account = SmoothAccount.objects.filter(user=user).first()
    if not smooth_account or not smooth_account.smooth_api_key:
        raise RuntimeError(
            f"No Smooth API key for user {user.pk} — provisioning may still be pending"
        )

    resume_path    = _get_resume_path(user)
    profile_prompt = _build_profile_prompt(user)

    # Enforce daily cap — count how many external jobs were already applied today
    applied_today = _applied_today_count(user)
    remaining_quota = DAILY_APPLY_LIMIT - applied_today

    if remaining_quota <= 0:
        logger.info(
            f"Daily limit of {DAILY_APPLY_LIMIT} external applications reached — skipping",
            extra={"user_id": user.pk, "applied_today": applied_today},
        )
        return []

    jobs = _get_external_jobs(user, limit=remaining_quota)

    if not jobs:
        logger.info("No external jobs to apply for", extra={"user_id": user.pk})
        return []

    logger.info(
        f"Applying to {len(jobs)} external job(s) "
        f"({applied_today}/{DAILY_APPLY_LIMIT} already applied today)",
        extra={"user_id": user.pk},
    )

    results = []
    for i, job in enumerate(jobs, 1):
        job_url = job.apply_url or job.job_url

        logger.info(f"[{i}/{len(jobs)}] {job.job_title} — {job_url}", extra={"user_id": user.pk})

        try:
            result = _apply_to_job(job_url, resume_path, smooth_account.smooth_api_key, profile_prompt)
            hireone_status = STATUS_MAP.get(result["status"], JobStatus.Retry_Scheduled)
        except Exception as e:
            logger.error(f"Smooth apply error for job {job.pk}: {e}", extra={"user_id": user.pk})
            hireone_status = JobStatus.Retry_Scheduled

        job.status = hireone_status
        job.save(update_fields=["status"])

        results.append({
            "job_id":    job.pk,
            "job_title": job.job_title,
            "status":    hireone_status,
        })
        
        # Brief pause between applications to avoid rate-limiting
        if i < len(jobs):
            time.sleep(3)

    logger.info(
        f"External apply complete: {len(results)} processed",
        extra={"user_id": user.pk},
    )
    return results
