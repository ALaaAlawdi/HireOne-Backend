"""
Write the user's DB profile data to their LinkedIn account via Playwright.

Entry point: update_linkedin_profile(user, page)

Each section (About, Experience, Education, Certifications) is handled by a
dedicated helper that navigates to LinkedIn's edit URL, fills the form, and
saves. All helpers share _click_save() and _fill_date_fields().
"""

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError
from apps.core.logger import setup_logger
from authapp.linkedin_profile_mapper import build_person_from_db

logger = setup_logger(__name__)


# ── Shared helpers ────────────────────────────────────────────────────────────

def _click_save(page: Page) -> None:
    for sel in ['button:has-text("Save")', 'button[aria-label*="Save" i]']:
        btn = page.locator(sel).last
        if btn.count() > 0:
            try:
                if btn.is_visible():
                    btn.click(force=True)
                    page.wait_for_timeout(3_000)
                    return
            except Exception:
                continue
    raise RuntimeError("Save button not found on page")


def _fill_date_fields(page: Page, label_prefix: str, date_str: str) -> None:
    """Fill month dropdown + year input from a date string like 'Jan 2021' or '2021'."""
    if not date_str or date_str.lower() == "present":
        return
    parts = date_str.strip().split()
    if len(parts) == 2:
        month_name, year = parts
        # Month dropdown: find the <select> nearest to the label containing label_prefix
        month_sel = page.locator("select").filter(has_text=label_prefix).first
        if month_sel.count() == 0:
            # Fallback: any select whose parent label matches
            month_sel = page.get_by_label(f"{label_prefix} month").first
        if month_sel.count() > 0:
            try:
                month_sel.select_option(label=month_name)
            except Exception as e:
                logger.warning(f"Could not select month '{month_name}' for '{label_prefix}': {e}")
        year_input = page.get_by_label(f"{label_prefix} year").first
        if year_input.count() > 0:
            year_input.fill(year)
    elif len(parts) == 1:
        year_input = page.get_by_label(f"{label_prefix} year").first
        if year_input.count() > 0:
            year_input.fill(parts[0])


def _goto_edit(page: Page, url: str) -> bool:
    """Navigate to a LinkedIn edit URL. Returns False if the page looks wrong."""
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        page.wait_for_timeout(3_000)
        return True
    except Exception as e:
        logger.warning(f"Navigation to {url} failed: {e}")
        return False


# ── Section updaters ──────────────────────────────────────────────────────────

def _update_about(page: Page, about_text: str) -> None:
    if not about_text:
        return
    if not _goto_edit(page, "https://www.linkedin.com/in/me/edit/about/"):
        return
    textarea = page.locator("textarea").first
    if textarea.count() == 0:
        logger.warning("About textarea not found — skipping About update")
        return
    textarea.fill(about_text)
    page.wait_for_timeout(500)
    try:
        _click_save(page)
        logger.info("About section updated.")
    except Exception as e:
        logger.error(f"Failed to save About section: {e}")


def _add_experiences(page: Page, experiences: list) -> None:
    for exp in experiences:
        if not exp.position_title and not exp.institution_name:
            continue
        if not _goto_edit(page, "https://www.linkedin.com/in/me/edit/experience/new/"):
            continue
        try:
            # Title
            title_input = page.get_by_label("Title*").first
            if title_input.count() > 0:
                title_input.fill(exp.position_title or "")

            # Company (autocomplete — type slowly then Escape to keep typed value)
            company_input = page.get_by_label("Company*").first
            if company_input.count() > 0:
                company_input.type(exp.institution_name or "", delay=50)
                page.wait_for_timeout(1_000)
                page.keyboard.press("Escape")

            # Employment type dropdown — skip (leave default)

            # Dates
            _fill_date_fields(page, "Start date", exp.from_date)
            if exp.to_date and exp.to_date.lower() != "present":
                _fill_date_fields(page, "End date", exp.to_date)
            else:
                current_cb = page.get_by_label("I currently work in this role").first
                if current_cb.count() > 0:
                    try:
                        current_cb.check()
                    except Exception:
                        pass

            # Description
            if exp.description:
                desc = page.get_by_label("Description").first
                if desc.count() > 0:
                    desc.fill(exp.description)

            _click_save(page)
            logger.info(f"Experience added: {exp.position_title} at {exp.institution_name}")

        except Exception as e:
            logger.error(f"Failed to add experience '{exp.position_title}': {e}")


def _add_educations(page: Page, educations: list) -> None:
    for edu in educations:
        if not edu.institution_name:
            continue
        if not _goto_edit(page, "https://www.linkedin.com/in/me/edit/education/new/"):
            continue
        try:
            # School (autocomplete)
            school_input = page.get_by_label("School*").first
            if school_input.count() > 0:
                school_input.type(edu.institution_name or "", delay=50)
                page.wait_for_timeout(1_000)
                page.keyboard.press("Escape")

            # Degree
            if edu.degree:
                degree_input = page.get_by_label("Degree").first
                if degree_input.count() > 0:
                    degree_input.fill(edu.degree)

            # Dates
            _fill_date_fields(page, "Start date", edu.from_date)
            _fill_date_fields(page, "End date", edu.to_date)

            _click_save(page)
            logger.info(f"Education added: {edu.institution_name}")

        except Exception as e:
            logger.error(f"Failed to add education '{edu.institution_name}': {e}")


def _add_certifications(page: Page, accomplishments: list) -> None:
    for acc in accomplishments:
        if acc.category != "certification" or not acc.title:
            continue
        if not _goto_edit(page, "https://www.linkedin.com/in/me/edit/certifications/new/"):
            continue
        try:
            name_input = page.get_by_label("Name*").first
            if name_input.count() > 0:
                name_input.fill(acc.title)

            if acc.issuer:
                org_input = page.get_by_label("Issuing organization").first
                if org_input.count() > 0:
                    org_input.type(acc.issuer, delay=50)
                    page.wait_for_timeout(1_000)
                    page.keyboard.press("Escape")

            if acc.credential_url:
                url_input = page.get_by_label("Credential URL").first
                if url_input.count() > 0:
                    url_input.fill(acc.credential_url)

            _click_save(page)
            logger.info(f"Certification added: {acc.title}")

        except Exception as e:
            logger.error(f"Failed to add certification '{acc.title}': {e}")


# ── Main entry point ──────────────────────────────────────────────────────────

def update_linkedin_profile(user, page: Page) -> None:
    """
    Write the user's DB profile data to their LinkedIn account.
    Assumes the page is already logged in and on the LinkedIn feed.
    """
    person = build_person_from_db(user)
    logger.info(
        f"Starting LinkedIn profile update for user {user.pk}",
        extra={"user_id": user.pk},
    )

    _update_about(page, person.about)
    _add_experiences(page, person.experiences)
    _add_educations(page, person.educations)
    _add_certifications(page, person.accomplishments)

    logger.info(
        f"LinkedIn profile update complete for user {user.pk}",
        extra={"user_id": user.pk},
    )
