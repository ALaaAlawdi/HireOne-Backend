import asyncio
import json
import random
from datetime import datetime
from typing import List, Optional, Dict, Any
from urllib.parse import urlencode
from apps.core.logger import setup_logger
from linkedin.linkedin_scraper import BrowserManager, JobSearchScraper, JobScraper, ConsoleCallback
from linkedin.linkedin_scraper.core.exceptions import RateLimitError


logger = setup_logger(__name__)


class RobustJobScraper(JobScraper):
    """
    Enhanced JobScraper with robust field extraction.
    """

    async def _first_text(self, selectors: List[str]) -> Optional[str]:
        """
        Try each CSS selector in order and return the inner text of the first
        element found that has non-empty content. Returns None if no match.
        """
        for selector in selectors:
            try:
                locator = self.page.locator(selector)
                if await locator.count() > 0:
                    text = await locator.first.inner_text()
                    if text and text.strip():
                        return text.strip()
            except Exception:
                continue
        return None

    async def scrape_detailed(self, linkedin_url: str) -> Dict[str, Any]:
        try:
            job = await self.scrape(linkedin_url)

            salary = await self._extract_salary()
            work_type = await self._extract_work_type()
            apply_url = await self._extract_apply_url()
            is_easy_apply = await self._check_easy_apply()
            job_description = await self._get_description()

            return {
                "job_title": job.job_title or "",
                "company_name": job.company or "",
                "company_url": job.company_linkedin_url or "",
                "location": job.location or "",
                "job_url": job.linkedin_url or linkedin_url,
                "apply_url": apply_url or linkedin_url,
                "work_type": work_type or "unknown",
                "posted_at": job.posted_date or "",
                "salary": salary or "",
                "description": job_description or "",
                "is_easy_apply": is_easy_apply,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        except RateLimitError:
            logger.error(f"Rate limit hit while scraping {linkedin_url}")
            raise
        except Exception as e:
            logger.warning(f"Error scraping {linkedin_url}: {e}")
            return {"job_url": linkedin_url, "error": str(e)}

    async def _get_description(self) -> Optional[str]:
        try:
            return await self._first_text([
                "div.show-more-less-html__markup",  # Public page
                "#job-details",                     # Logged-in view
                "div.description__text--rich",      # Fallback
            ])
        except Exception as e:
            logger.warning(f"Error extracting description: {e}")
        return None

    async def _get_posted_date(self) -> Optional[str]:
        """
        Extract the posted date of a LinkedIn job.
        Returns text such as "3 weeks ago" or its Arabic equivalent.
        """
        return await self._first_text([
            "span.posted-time-ago__text.topcard__flavor--metadata",
            "span:has-text('ago')",
            "span:has-text('قبل')",
        ])

    async def _extract_salary(self) -> str:
        selectors = [
            'span.job-insight:has-text("$")',
            'div.job-insight:has-text("$")',
            '.salary-info',
            'span:has-text("/yr")',
            'span:has-text("/hr")',
        ]
        for selector in selectors:
            try:
                elem = self.page.locator(selector).first
                if await elem.count() > 0:
                    text = await elem.inner_text()
                    if "$" in text:
                        return text.strip()
            except Exception:
                continue
        return ""

    async def _extract_work_type(self) -> Optional[str]:
        """
        Extract the employment/work type from the job criteria section.
        """
        try:
            items = self.page.locator("li.description__job-criteria-item")
            count = await items.count()

            for i in range(count):
                header = await items.nth(i).locator("h3").inner_text()
                if "نوع التوظيف" in header or "Employment type" in header or "work type" in header:
                    value = await items.nth(i).locator(
                        "span.description__job-criteria-text--criteria"
                    ).inner_text()
                    return value.strip()

        except Exception as e:
            logger.warning(f"Error extracting work type: {e}")

        return None

    async def _extract_apply_url(self) -> str:
        try:
            apply_btn = self.page.locator(
                'button.jobs-apply-button--external, a.jobs-apply-button--external'
            ).first
            if await apply_btn.count() > 0:
                href = await apply_btn.get_attribute('href')
                if href:
                    return href
        except Exception:
            pass
        return ""

    async def _check_easy_apply(self) -> bool:
        """
        Detect whether the job uses LinkedIn Easy Apply (on-site) or an
        external application link (off-site).

        Detection priority (most → least reliable):

        1. data-tracking-control-name attribute
           - contains "onsite"        → Easy Apply
           - contains "offsite"/"outlet-button" → External

        2. Offsite SVG icon class
           - "apply-button__offsite-apply-icon-svg" present → External

        3. CSS class on the apply button
           - "apply-button--default"  → Easy Apply
           - "sign-up-modal__outlet"  → External

        4. data-reference-id / data-tracking-id (Easy Apply-only attributes)
        """
        try:
            html = await self.page.content()

            # ── Check 1: data-tracking-control-name (most reliable) ───────────
            # Easy Apply: "public_jobs_apply-link-onsite"
            # External:   "public_jobs_contextual-sign-in-modal_ssr-ui-lib-outlet-button"
            if "apply-link-onsite" in html:
                return True
            if "offsite" in html or "outlet-button" in html:
                return False

            # ── Check 2: offsite SVG icon — only present on external buttons ──
            if "apply-button__offsite-apply-icon-svg" in html:
                return False

            # ── Check 3: CSS class on the button ──────────────────────────────
            if await self.page.locator(".apply-button--default").count() > 0:
                return True
            if await self.page.locator(".sign-up-modal__outlet").count() > 0:
                return False

            # ── Check 4: data-reference-id is only set on Easy Apply buttons ──
            if await self.page.locator("[data-reference-id]").count() > 0:
                return True

        except Exception as e:
            logger.error(f"Error detecting easy apply status: {e}")

        # Default: assume external if nothing matched
        return False


class RobustJobSearchScraper(JobSearchScraper):
    """
    Enhanced JobSearchScraper with complete filter support (time, easy apply).
    """

    def _build_search_url(
        self,
        keywords: str,
        location: str,
        time_filter: str = "past_week",
        easy_apply: bool = False,
    ) -> str:
        base_url = "https://www.linkedin.com/jobs/search/"
        params = {'keywords': keywords, 'location': location}

        time_map = {
            "past_day": "r86400",
            "past_week": "r604800",
            "past_month": "r2592000",
        }
        if time_filter in time_map:
            params['f_TPR'] = time_map[time_filter]

        if easy_apply:
            params['f_AL'] = 'true'

        logger.debug(f"Search params: {params}")
        return f"{base_url}?{urlencode(params)}"

    async def search_jobs(
        self,
        keywords: str,
        location: str,
        time_filter: str = "past_week",
        limit: int = 25,
        easy_apply: bool = False,
    ) -> List[str]:
        url = self._build_search_url(keywords, location, time_filter, easy_apply)
        logger.info(
            f"Searching — keywords: {keywords}, location: {location}, "
            f"time: {time_filter}, easy_apply: {easy_apply}"
        )
        logger.info(f"Search URL: {url}")

        await self.navigate_and_wait(url)
        await asyncio.sleep(random.uniform(2, 5))

        try:
            await self.page.wait_for_selector('a[href*="/jobs/view/"]', timeout=15000)
        except Exception:
            logger.warning(f"No jobs found for {keywords} in {location}")
            return []

        await self.scroll_page_to_bottom(pause_time=2, max_scrolls=5)
        job_urls = await self._extract_job_urls(limit)
        logger.info(f"Found {len(job_urls)} job URLs")
        return job_urls


async def run_linkedin_scraper(
    keywords: str,
    location: str,
    time_filter: str = "past_week",
    limit: int = 25,
    easy_apply: bool = False,
    session_file: str = None,
):
    """
    Main entry point for the robust LinkedIn scraper.

    Args:
        keywords: Job title/keywords to search for
        location: Location to search in
        time_filter: Filter by posting date (past_day, past_week, past_month)
        limit: Maximum number of jobs to scrape (default: 25)
        easy_apply: Filter to only Easy Apply jobs (default: False)
        session_file: Optional path to a saved LinkedIn session

    Returns:
        List of dicts containing full job information
    """
    results = []
    user_agent = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )

    try:
        async with BrowserManager(
            headless=False, user_agent=user_agent, args=["--lang=en-US"]
        ) as browser:
            if session_file:
                try:
                    await browser.load_session(session_file)
                    logger.info(f"Loaded session from {session_file}")
                except Exception as e:
                    logger.warning(f"Could not load session: {e}")

            search_scraper = RobustJobSearchScraper(browser.page)
            job_urls = await search_scraper.search_jobs(
                keywords=keywords,
                location=location,
                time_filter=time_filter,
                limit=limit,
                easy_apply=easy_apply,
            )

            if not job_urls:
                logger.warning(f"No jobs found for: {keywords} in {location}")
                return []

            logger.info(f"Starting to scrape {len(job_urls)} jobs...")
            job_scraper = RobustJobScraper(browser.page)

            for i, url in enumerate(job_urls, 1):
                logger.info(f"[{i}/{len(job_urls)}] Scraping: {url}")
                try:
                    job_data = await job_scraper.scrape_detailed(url)
                    if "error" not in job_data:
                        results.append(job_data)
                        logger.info(f"Scraped: {job_data.get('job_title', 'Unknown')}")
                    else:
                        logger.warning(f"Failed to scrape job: {job_data.get('error')}")
                except RateLimitError:
                    logger.error("Rate limit detected — stopping to prevent ban.")
                    break
                except Exception as e:
                    logger.error(f"Error scraping job {url}: {e}")
                    continue

                if i < len(job_urls):
                    delay = random.uniform(8,15)
                    logger.debug(f"Waiting {delay:.1f}s before next job...")
                    await asyncio.sleep(delay)

        logger.info(f"Scraping complete — {len(results)} jobs scraped successfully.")

    except Exception as e:
        logger.error(f"Critical error in scraper: {e}")

    return results
