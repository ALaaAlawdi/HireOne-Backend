import asyncio
import logging
import json
import random
from datetime import datetime
from typing import List, Optional, Dict, Any
from urllib.parse import urlencode

from linkedin.linkedin_scraper import BrowserManager, JobSearchScraper, JobScraper, ConsoleCallback
from linkedin.linkedin_scraper.core.exceptions import RateLimitError

# job Scraper 


logger = logging.getLogger(__name__)



class RobustJobScraper(JobScraper):
    """
    Enhanced JobScraper with robust field extraction.
    """
    async def scrape_detailed(self, linkedin_url: str) -> Dict[str, Any]:
        try:
            # Base scrape for standard fields
            job = await self.scrape(linkedin_url)
            
            # Additional extraction for requested fields
            salary = await self._extract_salary()
            work_type = await self._extract_work_type()
            apply_url = await self._extract_apply_url()
            is_easy_apply = await self._check_easy_apply()
            

            # Construct the final object in the user's requested format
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
                "description": job.job_description or "",
                "is_easy_apply": is_easy_apply,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        except RateLimitError:
            logger.error(f"Rate limit hit while scraping {linkedin_url}")
            raise
        except Exception as e:
            logger.warning(f"Error scraping {linkedin_url}: {e}")
            return {"job_url": linkedin_url, "error": str(e)}

    async def _extract_salary(self) -> str:
        selectors = [
            'span.job-insight:has-text("$")',
            'div.job-insight:has-text("$")',
            '.salary-info',
            'span:has-text("/yr")',
            'span:has-text("/hr")'
        ]
        for selector in selectors:
            try:
                elem = self.page.locator(selector).first
                if await elem.count() > 0:
                    text = await elem.inner_text()
                    if "$" in text:
                        return text.strip()
            except: continue
        return ""

    async def _extract_work_type(self) -> str:
        types = ["Full-time", "Part-time", "Contract", "Temporary", "Internship", "Remote", "Hybrid", "On-site"]
        try:
            # Often found in job insights or top section
            elements = await self.page.locator('.job-details-jobs-unified-top-card__job-insight').all_inner_texts()
            combined_text = " ".join(elements)
            for t in types:
                if t.lower() in combined_text.lower():
                    return t
        except:
            pass
        return "unknown"

    async def _extract_apply_url(self) -> str:
        try:
            # Look for external apply button
            apply_btn = self.page.locator('button.jobs-apply-button--external, a.jobs-apply-button--external').first
            if await apply_btn.count() > 0:
                # Sometimes it's a link, sometimes it triggers a popup
                href = await apply_btn.get_attribute('href')
                if href: return href
        except: pass
        return ""

    async def _check_easy_apply(self) -> bool:
        try:
            return await self.page.locator('button:has-text("Easy Apply")').count() > 0
        except: return False



class RobustJobSearchScraper(JobSearchScraper):
    """
    Enhanced JobSearchScraper with complete filter support (time, easy apply).
    """
    def _build_search_url(
        self, 
        keywords: str, 
        location: str, 
        time_filter: str = "past_week",
        easy_apply: bool = False
    ) -> str:
        base_url = "https://www.linkedin.com/jobs/search/"
        params = {'keywords': keywords, 'location': location}
        
        # Map time filters to LinkedIn params
        time_map = {
            "past_day": "r86400",
            "past_week": "r604800",
            "past_month": "r2592000"
        }
        
        if time_filter in time_map:
            params['f_TPR'] = time_map[time_filter]
        
        # Add Easy Apply filter if requested
        if easy_apply:
            params['f_AL'] = 'true'
            
        return f"{base_url}?{urlencode(params)}"

    async def search_jobs(
        self, 
        keywords: str, 
        location: str, 
        time_filter: str = "past_week",
        limit: int = 25,
        easy_apply: bool = False
    ) -> List[str]:
        
        url = self._build_search_url(
            keywords, location, time_filter, easy_apply
        )
        logger.info(
            f"Searching with filters - Keywords: {keywords}, Location: {location}, Time: {time_filter}, Easy Apply: {easy_apply}"
        )
        logger.info(f"Search URL: {url}")
        
        await self.navigate_and_wait(url)
        
        # Anti-detection: Random wait
        await asyncio.sleep(random.uniform(2, 5))
        
        try:
            await self.page.wait_for_selector('a[href*="/jobs/view/"]', timeout=15000)
        except:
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
    limit: int = 5, 
    easy_apply: bool = False,
    session_file: str = None
):
    """
    Main entry point for the robust scraper.
    
    Args:
        keywords: Job title/keywords to search for
        location: Location to search in
        time_filter: Filter jobs by posting date (past_day, past_week, past_month)
        limit: Maximum number of jobs to scrape (default: 25)
        easy_apply: Filter to only Easy Apply jobs (default: False)
        session_file: Optional path to saved LinkedIn session
        
    Returns:
        List of dictionaries containing full job information
    """
    results = []
    # Use a custom user agent to reduce detection
    user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    
    try:
        async with BrowserManager(headless=True, user_agent=user_agent) as browser:
            # Load session if provided to avoid login/checkpoints
            if session_file:
                try:
                    await browser.load_session(session_file)
                    logger.info(f"Loaded session from {session_file}")
                except Exception as e:
                    logger.warning(f"Could not load session: {e}")

            # Search for jobs with all filters
            search_scraper = RobustJobSearchScraper(browser.page)
            job_urls = await search_scraper.search_jobs(
                keywords=keywords, 
                location=location, 
                time_filter=time_filter, 
                limit=limit,
                easy_apply=easy_apply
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
                    
                    # Validate that we got meaningful data
                    if "error" not in job_data:
                        results.append(job_data)
                        
                        logger.info(f"✓ Successfully scraped: {job_data.get('job_title', 'Unknown')}")
                    else:
                        logger.warning(f"✗ Failed to scrape job: {job_data.get('error')}")
                        
                except RateLimitError:
                    logger.error("Rate limit detected! Stopping to prevent ban.")
                    break
                except Exception as e:
                    logger.error(f"Error scraping job {url}: {e}")
                    continue
                
                # Anti-detection: Random delay between jobs
                if i < len(job_urls):
                    delay = random.uniform(1,5)
                    logger.info(f"⏳ Waiting {delay:.1f}s before next job...")
                    await asyncio.sleep(delay)

        logger.info(f"✓ Scraping complete! Total jobs successfully scraped: {len(results)}")

    except Exception as e:
        logger.error(f"Critical error in scraper: {e}")
    
    return results


