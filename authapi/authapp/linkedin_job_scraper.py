import re
import time
import random
import requests
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
from apps.core.logger import setup_logger
from apps.profiles.models import UserPreferences
from apps.jobs.queries import save_jobs_from_response
from authapp.linkedin_apply_resolver import resolve_apply_url as _resolve_apply_url

logger = setup_logger(__name__)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
_SESSION = requests.Session()
_SESSION.headers.update(_HEADERS)

_TIME_MAP = {"past_day": "r86400", "past_week": "r604800", "past_month": "r2592000"}

_POSTED_RE = re.compile(
    r"(?:Reposted\s+)?(\d+)\s+(minute|hour|day|week|month)s?\s+ago",
    re.IGNORECASE,
)


def parse_posted_at(raw: str, scraped_at: datetime) -> str:
    """
    Convert a relative LinkedIn posted string to an ISO-8601 datetime string.
    Examples: "Reposted 6 days ago" → "2026-04-19T10:30:00"
              "36 minutes ago"       → "2026-04-25T09:54:00"
    Returns empty string if the format is not recognised.
    """
    if not raw:
        return ""
    m = _POSTED_RE.search(raw)
    if not m:
        return ""
    amount = int(m.group(1))
    unit   = m.group(2).lower()
    delta_map = {
        "minute": timedelta(minutes=amount),
        "hour":   timedelta(hours=amount),
        "day":    timedelta(days=amount),
        "week":   timedelta(weeks=amount),
        "month":  timedelta(days=amount * 30),
    }
    delta = delta_map.get(unit)
    if delta is None:
        return ""
    return (scraped_at - delta).strftime("%Y-%m-%dT%H:%M:%S")


def _search(keywords, location, limit=25, easy_apply=False, time_filter="past_day") -> list:
    params = {
        "keywords": keywords,
        "location": location,
        "f_TPR": _TIME_MAP.get(time_filter, "r86400"),
        "start": 0,
        "count": limit,
        "redirect": "false",
        "position": 1,
        "pageNum": 0,
    }
    if easy_apply:
        params["f_AL"] = "true"

    try:
        resp = _SESSION.get(
            "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search",
            params=params,
            timeout=15,
        )
        if resp.status_code != 200:
            logger.warning(f"LinkedIn guest API {resp.status_code} for '{keywords}'/'{location}'")
            return []
    except Exception as e:
        logger.error(f"LinkedIn guest API request failed: {e}")
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    jobs = []
    for card in soup.find_all("li")[:limit]:
        try:
            title_el   = card.find("h3", class_=lambda c: c and "base-search-card__title" in c)
            company_el = card.find("h4", class_=lambda c: c and "base-search-card__subtitle" in c)
            loc_el     = card.find("span", class_=lambda c: c and "job-search-card__location" in c)
            date_el    = card.find("time")
            link_el    = card.find("a", class_=lambda c: c and "base-card__full-link" in c)

            title   = title_el.get_text(strip=True)   if title_el   else ""
            company = company_el.get_text(strip=True) if company_el else ""
            loc     = loc_el.get_text(strip=True)     if loc_el     else ""
            posted  = date_el.get("datetime", "")     if date_el    else ""
            url     = link_el.get("href", "").split("?")[0] if link_el else ""
            is_easy = bool(card.find("span", class_=lambda c: c and "easy-apply" in c))

            if not title and not url:
                continue

            jobs.append({
                "job_title":    title,
                "company_name": company,
                "location":     loc,
                "posted_at":    posted,
                "job_url":      url,
                "is_easy_apply": is_easy,
            })
        except Exception:
            continue

    return jobs


def _detail(url: str) -> dict:
    try:
        resp = _SESSION.get(url, timeout=15)
        if resp.status_code != 200:
            return {}
    except Exception:
        return {}

    scraped_at = datetime.now()
    html = resp.text
    soup = BeautifulSoup(html, "lxml")

    def t(sel):
        el = soup.select_one(sel)
        return el.get_text(strip=True) if el else ""

    description = (
        t("div.show-more-less-html__markup")
        or t("div.description__text--rich")
        or t("#job-details")
    )

    posted_raw = t("span.posted-time-ago__text.topcard__flavor--metadata")
    if not posted_raw:
        for span in soup.select("span"):
            txt = span.get_text(strip=True)
            if "ago" in txt or "قبل" in txt:
                posted_raw = txt
                break

    salary = ""
    for el in soup.select("span, div"):
        txt = el.get_text(strip=True)
        if "$" in txt and ("/yr" in txt or "/hr" in txt or "year" in txt.lower()):
            salary = txt
            break

    work_type = ""
    for item in soup.select("li.description__job-criteria-item"):
        h = item.select_one("h3")
        v = item.select_one("span.description__job-criteria-text--criteria")
        if h and v and any(k in h.get_text() for k in ("Employment type", "نوع التوظيف")):
            work_type = v.get_text(strip=True)
            break

    apply_btn = soup.select_one("a.jobs-apply-button--external, button.jobs-apply-button--external")
    apply_url = apply_btn.get("href", "") if apply_btn else ""

    if "apply-link-onsite" in html:
        is_easy = True
    elif "apply-button__offsite-apply-icon-svg" in html or "outlet-button" in html:
        is_easy = False
    elif "apply-button--default" in html:
        is_easy = True
    else:
        is_easy = False

    return {
        "description":   description[:800] if description else "",
        "posted_raw":    posted_raw,
        "posted_at":     parse_posted_at(posted_raw, scraped_at),
        "salary":        salary,
        "work_type":     work_type,
        "apply_url":     apply_url,
        "is_easy_apply": is_easy,
        "created_at":    scraped_at.strftime("%Y-%m-%d %H:%M:%S"),
    }


def scrape_and_save_jobs_for_user(user) -> tuple:
    """
    Entry point for the Celery task.
    Reads UserPreferences, searches all title×location×easy_apply combos, saves to DB.
    Returns (success: bool, message: str).
    """
    prefs = UserPreferences.objects.filter(user_id=user).first()
    if not prefs:
        return False, f"No preferences for user {user.pk}"

    titles    = prefs.job_titles or []
    locations = prefs.job_locations or []

    flat_locs = []
    for loc in locations:
        if isinstance(loc, list):
            flat_locs.extend(l.strip() for l in loc if isinstance(l, str) and l.strip())
        elif isinstance(loc, str) and loc.strip():
            flat_locs.append(loc.strip())

    if not titles or not flat_locs:
        return False, f"User {user.pk} has no titles or locations configured"

    total_saved = 0
    for title in titles:
        for location in flat_locs:
            for easy_apply in [True, False]:
                logger.info(f"Searching: '{title}' | '{location}' | easy_apply={easy_apply}")
                jobs = _search(title, location, limit=25, easy_apply=easy_apply, time_filter="past_week")
                logger.info(f"Found {len(jobs)} jobs")

                for job in jobs:
                    url = job.get("job_url", "")
                    if url:
                        detail = _detail(url)
                        job.update(detail)
                        job["company_url"] = ""

                        # For external (non-easy-apply) jobs, resolve the real ATS apply URL
                        # if not job.get("is_easy_apply") and url:
                        #     try:
                        #         resolved = _resolve_apply_url(url)
                        #         if resolved.get("url"):
                        #             job["apply_url"] = resolved["url"]
                        #             logger.info(f"Resolved apply URL: {resolved['url']}")
                        #     except Exception as e:
                        #         logger.warning(f"Could not resolve apply URL for {url}: {e}")

                        time.sleep(random.uniform(0.5, 1.5))

                    try:
                        save_jobs_from_response(user, [job])
                        total_saved += 1
                    except Exception as e:
                        logger.warning(f"Failed to save job {url}: {e}")

                time.sleep(random.uniform(2, 4))
    
    return True, f"Saved {total_saved} jobs for user {user.pk}"
