"""
Standalone job scraper test — uses LinkedIn guest API (no login, no browser).

Usage:
    python test_job_scraper.py

Results printed as pandas table and saved to job_results.csv.
"""

import sys
import os
import time
import random
import django
from pathlib import Path
from dotenv import load_dotenv

# ── Bootstrap Django ───────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR.parent))

load_dotenv(BASE_DIR.parent / ".env", override=False)
load_dotenv(BASE_DIR / ".env", override=False)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "authapi.settings.local")
django.setup()

# ── Imports (after Django setup) ───────────────────────────────────────────────
import requests
import pandas as pd
from bs4 import BeautifulSoup

# ── Config ─────────────────────────────────────────────────────────────────────
TITLES    = ["Python Developer", "Backend Engineer"]
LOCATIONS = ["Ryaidh, Saudi Arabia", "Jeddah, Saudi Arabia"]
LIMIT        = 100          # jobs per search
EASY_APPLY   = False        # True = Easy Apply only
TIME_FILTER  = "past_week"  # past_day | past_week | past_month
# ──────────────────────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def search_jobs(keywords: str, location: str, limit: int = 10, easy_apply: bool = False, time_filter: str = "past_week") -> list:
    """
    Hit LinkedIn's public guest-jobs endpoint and return a list of job dicts.
    No login required.
    """
    time_map = {
        "past_day":   "r86400",
        "past_week":  "r604800",
        "past_month": "r2592000",
    }

    url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    params = {
        "keywords": keywords,
        "location": location,
        "f_TPR": time_map.get(time_filter, "r604800"),
        "start": 0,
        "count": limit,
        "redirect": "false",
        "position": 1,
        "pageNum": 0,
    }

    if easy_apply:
        params["f_AL"] = "true"

    print(f"  GET {url}?keywords={keywords}&location={location}")
    try:
        resp = SESSION.get(url, params=params, timeout=15)
        print(f"  HTTP {resp.status_code}")
        if resp.status_code != 200:
            print(f"  ERROR: {resp.text[:200]}")
            return []
    except Exception as e:
        print(f"  Request failed: {e}")
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    cards = soup.find_all("li")

    jobs = []
    for card in cards[:limit]:
        try:
            title_el    = card.find("h3", class_=lambda c: c and "base-search-card__title" in c)
            company_el  = card.find("h4", class_=lambda c: c and "base-search-card__subtitle" in c)
            location_el = card.find("span", class_=lambda c: c and "job-search-card__location" in c)
            date_el     = card.find("time")
            link_el     = card.find("a", class_=lambda c: c and "base-card__full-link" in c)
            is_easy_apply = bool(card.find("span", class_=lambda c: c and "easy-apply" in c))   
            title    = title_el.get_text(strip=True)    if title_el    else ""
            company  = company_el.get_text(strip=True)  if company_el  else ""
            location = location_el.get_text(strip=True) if location_el else ""
            posted   = date_el.get("datetime", "")      if date_el     else ""
            job_url  = link_el.get("href", "").split("?")[0] if link_el else ""

            if not title and not job_url:
                continue

            jobs.append({
                "job_title":       title,
                "company_name":    company,
                "location":        location,
                "posted_at":       posted,
                "job_url":         job_url,
                "search_title":    keywords,
                "search_location": location,
                "is_easy_apply":   is_easy_apply,
            })
        except Exception:
            continue

    return jobs


def scrape_job_detail(url: str) -> dict:
    """Fetch a LinkedIn public job detail page and extract all fields."""
    try:
        resp = SESSION.get(url, timeout=15)
        if resp.status_code != 200:
            return {"error": f"HTTP {resp.status_code}"}
    except Exception as e:
        return {"error": str(e)}

    html = resp.text
    soup = BeautifulSoup(html, "lxml")

    def text(selector):
        el = soup.select_one(selector)
        return el.get_text(strip=True) if el else ""

    # --- description (mirrors _get_description) ---
    description = (
        text("div.show-more-less-html__markup")
        or text("div.description__text--rich")
        or text("#job-details")
    )

    # --- posted date (mirrors _get_posted_date) ---
    posted_at = text("span.posted-time-ago__text.topcard__flavor--metadata")
    if not posted_at:
        for span in soup.select("span"):
            t = span.get_text(strip=True)
            if "ago" in t or "قبل" in t:
                posted_at = t
                break

    # --- salary (mirrors _extract_salary) ---
    salary = ""
    for el in soup.select("span, div"):
        t = el.get_text(strip=True)
        if "$" in t and ("/yr" in t or "/hr" in t or "year" in t.lower()):
            salary = t
            break

    # --- work type (mirrors _extract_work_type) ---
    work_type = ""
    for item in soup.select("li.description__job-criteria-item"):
        header_el = item.select_one("h3")
        value_el  = item.select_one("span.description__job-criteria-text--criteria")
        if header_el and value_el:
            header = header_el.get_text(strip=True)
            if any(k in header for k in ("Employment type", "نوع التوظيف", "work type")):
                work_type = value_el.get_text(strip=True)
                break

    # --- apply URL (mirrors _extract_apply_url) ---
    apply_url = ""
    apply_btn = soup.select_one(
        "a.jobs-apply-button--external, button.jobs-apply-button--external"
    )
    if apply_btn and apply_btn.get("href"):
        apply_url = apply_btn["href"]

    # --- easy apply (mirrors _check_easy_apply) ---
    if "apply-link-onsite" in html:
        is_easy_apply = True
    elif "apply-button__offsite-apply-icon-svg" in html or "offsite" in html or "outlet-button" in html:
        is_easy_apply = False
    elif "apply-button--default" in html:
        is_easy_apply = True
    else:
        is_easy_apply = False

    return {
        "description":   description[:600] if description else "",
        "posted_at":     posted_at,
        "salary":        salary,
        "work_type":     work_type,
        "apply_url":     apply_url,
        "is_easy_apply": is_easy_apply,
    }


def main():
    all_jobs = []

    for title in TITLES:
        for location in LOCATIONS:
            print(f"\n[Search] '{title}' | '{location}'")
            jobs = search_jobs(title, location, limit=LIMIT, easy_apply=EASY_APPLY, time_filter=TIME_FILTER)
            print(f"  -> {len(jobs)} jobs found")

            for i, job in enumerate(jobs, 1):
                url = job.get("job_url", "")
                if url:
                    print(f"  [{i}/{len(jobs)}] fetching detail: {url}")
                    detail = scrape_job_detail(url)
                    job.update(detail)
                    print(f"  -> {job.get('job_title')} | work_type={job.get('work_type')} | easy={job.get('is_easy_apply')}")
                    time.sleep(random.uniform(1.0, 2.0))

            all_jobs.extend(jobs)
            time.sleep(random.uniform(1.5, 3.0))   # be polite

    print(f"\n{'='*70}")
    print(f"Total jobs scraped: {len(all_jobs)}")
    print('='*70)

    if not all_jobs:
        print("No jobs found. LinkedIn may be rate-limiting or blocking the guest API.")
        return

    df = pd.DataFrame(all_jobs)

    display_cols = [c for c in [
        "job_title", "company_name", "location", "work_type",
        "is_easy_apply", "salary", "posted_at", "apply_url",
        "search_title", "search_location",
    ] if c in df.columns]

    pd.set_option("display.max_colwidth", 45)
    pd.set_option("display.max_rows", 300)
    pd.set_option("display.width", 220)

    print(df[display_cols].to_string(index=True))

    csv_path = BASE_DIR / "job_results.csv"
    df.to_csv(csv_path, index=False)
    print(f"\nSaved to: {csv_path}")


if __name__ == "__main__":
    main()
