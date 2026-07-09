"""
Extract external apply URLs for non-Easy-Apply LinkedIn jobs.

For each job with is_easy_apply=False and an empty apply_url, logs into
LinkedIn as the user, navigates to the job page, finds the
linkedin.com/safety/go/?url=... redirect link, decodes the destination URL,
and saves it to UserJobs.apply_url.
"""

import os
from urllib.parse import urlparse, parse_qs, unquote

from playwright.sync_api import sync_playwright

from apps.jobs.models import UserJobs
from apps.core.logger import setup_logger
from .easy_apply_jobs import (
    _get_linkedin_credentials,
    # _create_or_load_session,  # commented out — using local Playwright
    login_linkedin,
    LoginBlockedError,
)

logger = setup_logger(__name__)


def _extract_apply_url(page, job_url: str) -> tuple:
    """
    Navigate to a job page and inspect the apply button.

    Returns:
        (apply_url: str, is_easy_apply: bool, is_closed: bool)
        - apply_url is the decoded external URL, or '' if not found
        - is_easy_apply is True if an Easy Apply button is detected instead
        - is_closed is True if the job is no longer accepting applications
    """
    try:
        page.goto(job_url, wait_until="domcontentloaded", timeout=20_000)
        page.wait_for_timeout(3_000)

        # Check if job is closed
        if page.locator("div", has_text="No longer accepting applications").count() > 0:
            logger.info(f"[extract_apply_urls] Job closed: {job_url}")
            return "", False, True

        # Check for external apply URL
        anchors = page.locator("a[href*='/safety/go/']")
        for i in range(anchors.count()):
            href = anchors.nth(i).get_attribute("href") or ""
            params = parse_qs(urlparse(href).query)
            raw_url = (params.get("url") or [None])[0]
            if raw_url:
                return unquote(raw_url), False, False

        # No safety/go link found — treat as Easy Apply job
        return "", True, False

    except Exception as e:
        logger.warning(f"extract_apply_url error for {job_url}: {e}")
    return "", False, False


def extract_apply_urls_for_user(user) -> int:
    """
    Log in as user, extract apply_url for all external jobs missing it.
    Returns the number of URLs saved.
    """
    email, password = _get_linkedin_credentials(user)
    if not email:
        logger.info(f"[extract_apply_urls] No active LinkedIn credentials for user {user.pk} — skipping")
        return 0

    jobs = list(
        UserJobs.objects.filter(user_id=user, is_easy_apply=False, apply_url="")
        .exclude(job_url="")
    )
    if not jobs:
        logger.info(f"[extract_apply_urls] No pending external jobs for user {user.pk}")
        return 0

    logger.info(f"[extract_apply_urls] {len(jobs)} job(s) to process for user {user.pk}")

    # ── Browser phase: collect results (no DB writes inside playwright) ─────────
    # url_map:       job.pk -> decoded external URL
    # easy_apply_ids: set of job PKs that turned out to be Easy Apply
    # closed_ids:    set of job PKs where LinkedIn shows "No longer accepting applications"
    url_map = {}
    easy_apply_ids = set()
    closed_ids = set()

    # steel_client, session = _create_or_load_session(user)  # commented out — using local Playwright
    try:
        with sync_playwright() as pw:
            # browser = pw.chromium.connect_over_cdp(  # commented out — Steel CDP connection
            #     f"wss://connect.steel.dev?apiKey={os.getenv('STEEL_API_KEY')}&sessionId={session.id}"
            # )
            # context = browser.contexts[0]
            browser = pw.chromium.launch(headless=False)
            context = browser.new_context(
                locale="en-US",
                extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
            )
            page = context.new_page()
            try:
                logger.info(f"Logging in for user {user.pk}")
                login_linkedin(page, email, password)
                page.wait_for_timeout(2_000)
                if "/feed/" not in page.url:
                    raise RuntimeError(
                        f"LinkedIn login failed for user {user.pk} — not on feed after login"
                    )

                for job in jobs:
                    url, is_easy, is_closed = _extract_apply_url(page, job.job_url)
                    if is_closed:
                        closed_ids.add(job.pk)
                        logger.info(f"[extract_apply_urls] Job {job.pk} is closed — will mark as Closed")
                    elif url:
                        url_map[job.pk] = url
                        logger.info(f"[extract_apply_urls] Extracted URL for job {job.pk}: {url[:80]}")
                    elif is_easy:
                        easy_apply_ids.add(job.pk)
                        logger.info(f"[extract_apply_urls] Job {job.pk} is Easy Apply — will correct is_easy_apply")
                    else:
                        logger.info(f"[extract_apply_urls] No apply link found for job {job.pk}")
                    page.wait_for_timeout(1_500)
            finally:
                browser.close()
    except LoginBlockedError as e:
        logger.warning(f"[extract_apply_urls] Login blocked for user {user.pk}: {e}")
    finally:
        # Steel session release commented out — using local Playwright
        # try:
        #     steel_client.sessions.release(session.id)
        #     logger.info(f"[extract_apply_urls] Steel session released for user {user.pk}")
        # except Exception as e:
        #     logger.warning(f"[extract_apply_urls] Failed to release Steel session: {e}")
        pass

    # ── DB phase: save results after playwright exits ──────────────────────────
    saved = 0
    for job in jobs:
        fields = []
        if job.pk in closed_ids:
            job.status = "Closed"
            fields.append("status")
        elif job.pk in url_map:
            job.apply_url = url_map[job.pk]
            fields.append("apply_url")
        elif job.pk in easy_apply_ids:
            job.is_easy_apply = True
            fields.append("is_easy_apply")
        if fields:
            fields.append("updated_at")
            job.save(update_fields=fields)
            if "status" in fields:
                logger.info(f"[extract_apply_urls] Marked job {job.pk} as Closed")
            if "apply_url" in fields:
                saved += 1
                logger.info(f"[extract_apply_urls] Saved apply_url for job {job.pk}: {job.apply_url[:80]}")
            if "is_easy_apply" in fields:
                logger.info(f"[extract_apply_urls] Corrected is_easy_apply=True for job {job.pk}")

    logger.info(
        f"[extract_apply_urls] Done — {saved} URL(s) saved, "
        f"{len(closed_ids)} job(s) closed, "
        f"{len(easy_apply_ids)} job(s) corrected to Easy Apply, "
        f"for user {user.pk}"
    )
    return saved
