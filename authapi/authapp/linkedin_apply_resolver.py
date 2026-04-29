"""
LinkedIn external Apply URL resolver via the Voyager API.

Extracts the real company ATS URL for non-Easy-Apply jobs — more reliable
than DOM scraping because it works regardless of UI language or login state.

Usage:
    from authapp.linkedin_apply_resolver import resolve_apply_url

    result = resolve_apply_url(
        job_url    = "https://sa.linkedin.com/jobs/view/4399857752",
        li_at      = "AQE...",
        jsessionid = "ajax:1234567890",
    )
    # result["url"] → "https://careers.company.com/apply/..."
"""

import re
import requests
from urllib.parse import urlparse, parse_qs
from django.conf import settings
from apps.core.logger import setup_logger

logger = setup_logger(__name__)

_JOB_ID_RE = re.compile(r"/jobs/view/(?:[^/]+-)?(\d+)")


def extract_job_id(job_url: str) -> str | None:
    """
    Extract the numeric job ID from any LinkedIn job URL.

    Examples:
        https://sa.linkedin.com/jobs/view/4399857752            → "4399857752"
        https://www.linkedin.com/jobs/view/some-title-4399857752 → "4399857752"
    """
    m = _JOB_ID_RE.search(job_url)
    return m.group(1) if m else None


def get_apply_url_from_api(job_id: str, li_at: str, jsessionid: str) -> dict:
    """
    Call LinkedIn's internal Voyager API to get the apply method for a job.

    Returns a dict with keys:
        job_id, title, type ("offsite" | "easy_apply" | "unknown"), url,
        and for offsite jobs: origin, pathname, params, in_page_popup.

    Raises:
        requests.HTTPError  on non-2xx responses (except 403 which returns an error dict)
        ValueError          if job_id is empty
    """
    if not job_id:
        raise ValueError("job_id is required")

    api_url = f"https://www.linkedin.com/voyager/api/jobs/jobPostings/{job_id}"

    headers = {
        "accept":                    "application/vnd.linkedin.normalized+json+2.1",
        "csrf-token":                jsessionid,
        "x-restli-protocol-version": "2.0.0",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
    }
    cookies = {
        "li_at":      li_at,
        "JSESSIONID": f'"{jsessionid}"',
    }

    resp = requests.get(api_url, headers=headers, cookies=cookies, timeout=15)

    if resp.status_code == 403:
        logger.warning(f"Voyager API 403 for job {job_id} — credentials may be expired")
        return {"job_id": job_id, "type": "auth_error", "url": None,
                "error": "Not authenticated — check li_at and JSESSIONID."}

    resp.raise_for_status()
    data = resp.json()

    job_data     = data.get("data", {})
    apply_method = job_data.get("applyMethod", {})
    apply_type   = apply_method.get("$type", "")
    title        = job_data.get("title", "")

    if "OffsiteApply" in apply_type:
        raw_url = apply_method.get("companyApplyUrl", "")
        parsed  = urlparse(raw_url)
        params  = parse_qs(parsed.query)
        return {
            "job_id":        job_id,
            "title":         title,
            "type":          "offsite",
            "url":           raw_url,
            "origin":        f"{parsed.scheme}://{parsed.netloc}",
            "pathname":      parsed.path,
            "params":        {k: v[0] for k, v in params.items()},
            "in_page_popup": apply_method.get("inPageOffsiteApply", False),
        }

    if "OnsiteApply" in apply_type:
        return {
            "job_id": job_id,
            "title":  title,
            "type":   "easy_apply",
            "url":    f"https://www.linkedin.com/jobs/view/{job_id}/",
            "params": {},
        }

    logger.warning(f"Unknown apply type '{apply_type}' for job {job_id}")
    return {"job_id": job_id, "title": title, "type": "unknown", "url": None}


def resolve_apply_url(job_url: str, li_at: str = None, jsessionid: str = None) -> dict:
    """
    High-level wrapper: takes a full LinkedIn job URL, extracts the job ID,
    calls the Voyager API, and returns the apply info dict.

    li_at and jsessionid default to settings.LINKEDIN_LI_AT / LINKEDIN_JSESSIONID.
    Returns {"error": "...", "url": None} if the job ID cannot be parsed.
    """
    li_at      = li_at      or settings.LINKEDIN_LI_AT
    jsessionid = jsessionid or settings.LINKEDIN_JSESSIONID

    job_id = extract_job_id(job_url)
    if not job_id:
        logger.error(f"Could not extract job ID from URL: {job_url}")
        return {"job_url": job_url, "type": "parse_error",
                "url": None, "error": f"No job ID found in: {job_url}"}

    logger.info(f"Resolving apply URL for job {job_id}")
    result = get_apply_url_from_api(job_id, li_at, jsessionid)
    result["job_url"] = job_url
    return result


# ── Quick test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    import os
    import django
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    sys.path.insert(0, str(BASE_DIR))
    sys.path.insert(0, str(BASE_DIR.parent))
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR.parent / ".env", override=False)
    load_dotenv(BASE_DIR / ".env", override=False)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "authapi.settings.local")
    django.setup()

    _li_at      = sys.argv[1] if len(sys.argv) > 1 else ""
    _jsessionid = sys.argv[2] if len(sys.argv) > 2 else ""
    _job_url    = sys.argv[3] if len(sys.argv) > 3 else \
        "https://www.linkedin.com/jobs/view/4402420646"

    if not _li_at or not _jsessionid:
        print("Usage: python linkedin_apply_resolver.py <li_at> <jsessionid> [job_url]")
        sys.exit(1)

    import json
    result = resolve_apply_url(_job_url, _li_at, _jsessionid)
    print(json.dumps(result, indent=2))