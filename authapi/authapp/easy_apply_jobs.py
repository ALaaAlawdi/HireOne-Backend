"""
LinkedIn Easy Apply — Django-native implementation.

Replaces the standalone Flask /easy-apply/ service.
Called by the `run_scraper_for_single_user` Celery task.

Key differences from the Flask version:
  - All internal API calls replaced with direct ORM queries.
  - Steel profile lookup/save goes to SteelProfile model.
  - LinkedIn credentials read from UserLinkedInAccountCredentials model.
  - Resume path built from UserFiles model + settings.BASE_DIR.
  - Verification-code fetch kept as HTTP (calls internal /get-message-code/ view).
  - Chatbot answers kept as HTTP (external AI service).
"""

import concurrent.futures
import logging
import os
import random
import re
import time
from datetime import datetime
from pathlib import Path

import requests
from django.conf import settings
from django.utils import timezone
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
# from steel import Steel  # commented out — using local Playwright instead of Steel browser

from apps.jobs.models import UserJobs
from apps.linkedin.models import SteelProfile, UserLinkedInAccountCredentials
from apps.profiles.models import UserFiles
# settings
from django.conf import settings
from apps.core.logger import setup_logger

logger = setup_logger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────

EASY_APPLY_DAILY_LIMIT = int(os.getenv("EASY_APPLY_DAILY_LIMIT", 15))
CHATBOT_API_URL        = settings.CHATBOT_API_URL
HIREONE_API            = os.getenv("HIREONE_API", "http://127.0.0.1:8000/api")
IMAGE_PATH             = os.getenv("IMAGE_PATH", "")

JOB_STATUS_APPLIED      = "applied"
JOB_STATUS_CLOSED       = "Closed"
JOB_STATUS_RETRY        = "Retry Scheduled"
JOB_STATUS_DIRECT_APPLY = "direct apply"


# ── Database helpers (replace Flask internal HTTP calls) ──────────────────────

def _applied_today_count(user) -> int:
    """Count easy-apply jobs already applied to today for this user."""
    today = timezone.now().date()
    return UserJobs.objects.filter(
        user_id=user,
        is_easy_apply=True,
        status=JOB_STATUS_APPLIED,
        updated_at__date=today,
    ).count()


def _get_easy_apply_jobs(user) -> list:
    """
    Return all pending Easy Apply jobs for the user as dicts,
    shuffled randomly to vary the order each run.
    """
    skip = {JOB_STATUS_APPLIED, "Closed", "Close"}
    qs = UserJobs.objects.filter(user_id=user, is_easy_apply=True).exclude(status__in=skip)
    jobs = [
        {
            "id":         j.pk,
            "job_title":  j.job_title,
            "job_url":    j.job_url,
            "apply_url":  j.apply_url,
            "status":     j.status,
            "updated_at": j.updated_at.isoformat() if j.updated_at else None,
        }
        for j in qs
    ]
    random.shuffle(jobs)
    return jobs


def _get_linkedin_credentials(user):
    """Return (linkedin_email, linkedin_password) for the user's active LinkedIn account.
    Returns (None, None) if no account exists or is_linkedin_active=False."""
    from apps.linkedin.models import SmoothAccount
    account = SmoothAccount.objects.filter(user=user, is_linkedin_active=True).first()
    if not account or not account.smooth_email:
        return None, None
    return account.smooth_email, account.smooth_password


def _get_resume_path(user) -> str:
    """Return the full local path to the user's resume file."""
    user_file = UserFiles.objects.filter(user_id=user).first()
    if not user_file:
        raise FileNotFoundError(f"No resume on file for user {user.pk}")
    relative = user_file.resumePath.lstrip("/\\")
    return str(Path(settings.BASE_DIR) / relative)


def _get_steel_profile_id(user):
    """Return the stored Steel profile ID for the user, or None."""
    profile = SteelProfile.objects.filter(user=user).first()
    return profile.profile_id if profile else None


def _save_steel_profile_id(user, profile_id: str) -> None:
    """Persist a new Steel profile ID for the user."""
    SteelProfile.objects.create(user=user, profile_id=profile_id)


def _clear_steel_profile_id(user) -> None:
    """Delete the stored Steel profile for the user so the next run creates a fresh one."""
    SteelProfile.objects.filter(user=user).delete()


def _update_job_status(job_id, status: str) -> None:
    """Update a job's status in the database.
    Runs ORM in a thread to avoid SynchronousOnlyOperation inside sync_playwright's event loop.
    """
    def _do():
        updated = UserJobs.objects.filter(pk=job_id).update(status=status)
        if updated:
            logger.info(f"Job {job_id} → {status}")
        else:
            logger.warning(f"Job {job_id} not found when updating status to {status}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        ex.submit(_do).result()


def _fetch_verification_code(imap_email: str, imap_password: str) -> str:
    """
    Fetch the LinkedIn email-verification PIN from the user's domain IMAP inbox.
    Credentials are passed in — no ORM queries (safe to call inside Playwright context).
    """
    from authapp.email_helpers import fetch_linkedin_verification_code

    if not imap_email or not imap_password:
        raise RuntimeError("No IMAP credentials provided — cannot fetch verification code")

    code = fetch_linkedin_verification_code(imap_email, imap_password)
    if not code:
        raise RuntimeError("LinkedIn verification code not found in domain inbox")

    logger.info(f"Verification code retrieved from domain inbox for {imap_email}")
    return code


# ── Steel session management (commented out — using local Playwright) ──────────

# def _create_steel_session(
#     proxy_location: str = "RIYADH",
#     solve_cap: bool = True,
#     session_timeout: float = 900_000,  # 15 min — Steel hobby plan max
#     user_profile_id: str = None,
#     persist_profile: bool = False,
# ):
#     steel_client = Steel(steel_api_key=os.getenv("STEEL_API_KEY"))
#     kwargs = dict(
#         use_proxy={"geolocation": {"city": proxy_location}},
#         solve_captcha=solve_cap,
#         timeout=session_timeout,
#         persist_profile=persist_profile,
#     )
#     if user_profile_id:
#         kwargs["profile_id"] = user_profile_id
#
#     for attempt in range(1, 4):
#         try:
#             return steel_client, steel_client.sessions.create(**kwargs)
#         except Exception as e:
#             logger.warning(f"Steel session create failed (attempt {attempt}/3): {e}")
#             if attempt < 3:
#                 time.sleep(15)
#             else:
#                 raise


# _UUID_RE = re.compile(
#     r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$'
# )
#
# def _valid_uuid(value) -> bool:
#     return bool(value and _UUID_RE.match(str(value)))
#
#
# def _create_or_load_session(user):
#     """
#     Load the user's existing Steel profile or create a new one.
#     Saves new profile IDs to the SteelProfile model.
#     Returns (steel_client, session).
#     """
#     existing_profile_id = _get_steel_profile_id(user)
#
#     if _valid_uuid(existing_profile_id):
#         logger.info(f"Reusing Steel profile: {existing_profile_id}")
#         return _create_steel_session(
#             user_profile_id=existing_profile_id,
#             persist_profile=True,
#         )
#
#     logger.info("Creating new Steel session...")
#     steel_client, session = _create_steel_session(persist_profile=True)
#     if _valid_uuid(session.profile_id):
#         _save_steel_profile_id(user, session.profile_id)
#         logger.info(f"Steel profile saved: {session.profile_id}", extra={"user_id": user.pk})
#     else:
#         logger.warning(f"Steel returned no valid profile_id — session will not be reused", extra={"user_id": user.pk})
#     return steel_client, session


# ── Browser helpers ───────────────────────────────────────────────────────────

def detect_if_logged_in(page) -> bool:
    """Navigate to LinkedIn feed; if we land on /feed/ we are already signed in."""
    try:
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=60_000)
        return "feed" in page.url
    except Exception as e:
        logger.error(f"detect_if_logged_in error: {e}")
        return False


class LoginBlockedError(RuntimeError):
    """Raised when LinkedIn blocks login (CAPTCHA, 2FA, wrong password)."""


class EasyApplyLimitReachedError(RuntimeError):
    """Raised when LinkedIn shows the daily Easy Apply limit modal."""


def check_login_error(page, imap_email: str, imap_password: str) -> None:
    """Handle CAPTCHA, email-PIN verification, and wrong-password errors after login."""

    # ── CAPTCHA ───────────────────────────────────────────────────────────────
    try:
        captcha_iframe   = page.locator("iframe#captcha-internal")
        captcha_form     = page.locator("form#captcha-challenge")
        captcha_heading  = page.locator("h1")

        captcha_detected = (
            captcha_iframe.count() > 0
            or captcha_form.count() > 0
            or (
                captcha_heading.count() > 0
                and "security check" in captcha_heading.inner_text().strip().lower()
            )
            or "captcha" in page.url.lower()
        )

        if captcha_detected:
            logger.warning("CAPTCHA detected — giving Steel 20 s to auto-solve...")
            page.wait_for_timeout(20_000)
            still_blocked = (
                captcha_iframe.count() > 0
                or captcha_form.count() > 0
                or "captcha" in page.url.lower()
            )
            if still_blocked:
                raise LoginBlockedError("CAPTCHA not solved after 20 s — aborting session")
            logger.info("CAPTCHA resolved.")
        else:
            logger.info("No CAPTCHA detected.")
    except LoginBlockedError:
        raise
    except Exception as e:
        logger.warning(f"CAPTCHA detection error: {e}")

    # ── Email PIN verification ────────────────────────────────────────────────
    try:
        if page.locator("form#email-pin-challenge").count() > 0:
            logger.warning("LinkedIn requesting email verification PIN.")
            PIN_INPUT  = "#input__email_verification_pin"
            SUBMIT_BTN = "#email-pin-submit-button"

            page.wait_for_selector(PIN_INPUT, timeout=15_000)
            page.wait_for_timeout(5_000)

            code = _fetch_verification_code(imap_email, imap_password)
            page.fill(PIN_INPUT, code)
            page.wait_for_timeout(500)
            page.click(SUBMIT_BTN)
            try:
                page.wait_for_load_state("domcontentloaded", timeout=40_000)
            except Exception:
                pass

            if page.locator("form#email-pin-challenge").count() == 0:
                logger.info("Email PIN accepted.")
            else:
                logger.warning("Verification form still visible — may be wrong code.")
                page.wait_for_timeout(5_000)
            return
        else:
            logger.info("No email verification form found.")
    except Exception as e:
        raise Exception(f"Email verification handling failed: {e}")

    # ── Wrong password ────────────────────────────────────────────────────────
    try:
        alerts = page.locator("div[role='alert']")
        for i in range(alerts.count()):
            if "wrong email or password" in alerts.nth(i).inner_text().strip().lower():
                raise Exception("Login failed: wrong email or password.")
    except PlaywrightTimeoutError:
        pass

    # ── Security / 2FA headings — block immediately, no point waiting ────────
    for heading_text, error_msg in [
        ("security check",           "CAPTCHA security check required"),
        ("check your linkedin app",  "Two Factor SMS Authentication is enabled"),
        ("authenticator app",        "Two Factor Authentication App is enabled"),
    ]:
        try:
            h1 = page.locator("h1")
            h1.wait_for(state="visible", timeout=5_000)
            if heading_text in h1.inner_text().strip().lower():
                raise LoginBlockedError(f"Login blocked: {error_msg}")
        except PlaywrightTimeoutError:
            pass


def login_linkedin(page, email: str, password: str) -> bool:
    """Log in to LinkedIn. Returns True on success, raises on failure."""
    logger.info("Logging in to LinkedIn...")
    page.goto("https://www.linkedin.com/login", wait_until="load")
    page.wait_for_selector("input#username", timeout=10_000)

    page.type("input#username", email, delay=random.randint(100, 150))
    page.wait_for_timeout(random.randint(500, 1_500))
    page.type("input#password", password, delay=random.randint(100, 150))
    page.wait_for_timeout(random.randint(500, 1_500))

    submit_btn = page.locator("button[type='submit']")
    submit_btn.hover()
    page.wait_for_timeout(random.randint(200, 800))
    submit_btn.click()
    page.wait_for_timeout(random.randint(300, 500))

    check_login_error(page, email, password)
    page.wait_for_load_state("domcontentloaded", timeout=25_000)
    logger.info("LinkedIn login successful.")
    return True

def click_easy_apply_button(page):
    try:
        logger.info("🔍 Searching for Easy Apply button...")

        if page.is_closed():
            logger.error("❌ Page is closed.")
            return False

        try:
            page.wait_for_load_state("domcontentloaded", timeout=5000)
        except Exception as e:
            logger.warning(f"⚠️ Load timeout, continuing... {e}")

        # ── Close blocking modals ──
        for sel in ['button[aria-label="Dismiss"]', 'button[data-test-modal-close-btn]']:
            try:
                if page.locator(sel).count() > 0 and page.locator(sel).first.is_visible():
                    page.locator(sel).first.click(timeout=1500)
                    logger.info(f"🧹 Closed modal: {sel}")
            except:
                pass

        # ── Selectors (confirmed working on LinkedIn 2025) ──
        selectors = [
            'a[aria-label*="Easy Apply"]',      # ✅ PRIMARY — confirmed working
            'button[aria-label*="Easy Apply"]', # fallback for some jobs
        ]

        for sel in selectors:
            btn = page.locator(sel).last
            if btn.count() == 0:
                logger.info(f"⏭️ Not found: {sel}")
                continue

            try:
                btn.wait_for(state="visible", timeout=5000)
            except:
                logger.warning(f"⚠️ Button not visible: {sel}")
                continue

            btn.scroll_into_view_if_needed()
            btn.hover()
            page.wait_for_timeout(500)

            modal_found = False
            for attempt in range(1, 4):
                logger.info(f"🖱️ Attempt {attempt}/3 → {sel}")
                try:
                    btn.click(timeout=3000)
                except:
                    btn.click(force=True, timeout=3000)
                page.wait_for_timeout(12_000)
                # ✅ Correct modal detection for LinkedIn
                # LinkedIn uses z-index:500 overlay with class "theme--light"
                try:
                    page.wait_for_function(
                        """() => {
                            const el = document.elementFromPoint(
                                window.innerWidth/2, window.innerHeight/2
                            );
                            let node = el;
                            for (let i = 0; i < 10; i++) {
                                if (!node || node === document.body) break;
                                if (parseInt(getComputedStyle(node).zIndex) >= 200) return true;
                                node = node.parentElement;
                            }
                            return false;
                        }""",
                        timeout=5000
                    )
                    modal_found = True
                    logger.info(f"🟢 Modal detected on attempt {attempt}")
                    break
                except:
                    logger.warning(f"⚠️ Modal not detected after attempt {attempt}")
                    page.wait_for_timeout(800)

            if modal_found:
                logger.info(f"🎯 Easy Apply clicked via: {sel}")
                return True

        logger.error("❌ Easy Apply button not found.")
        return False

    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        return False

def ask_chatbot(label: str, user_id, retries: int = 3, timeout: int = 20) -> str:
    """Call the chatbot API to get an answer for a form field label."""
    if not CHATBOT_API_URL:
        raise RuntimeError("CHATBOT_API_URL is not configured — set it in .env")
    for attempt in range(1, retries + 1):
        try:
            logger.info(f"Chatbot request ({attempt}/{retries}) → {label}")
            resp = requests.post(
                CHATBOT_API_URL,
                json={"question": label, "user_id": user_id},
                timeout=timeout,
            )
            if resp.status_code != 200:
                logger.warning(f"Chatbot bad status {resp.status_code}, retrying...")
                continue

            answer = resp.json().get("response", {}).get("answer")

            # Unwrap nested dicts
            if isinstance(answer, dict) and "answer" in answer:
                answer = answer["answer"]
            if isinstance(answer, dict) and "string" in answer:
                answer = answer["string"]

            if not isinstance(answer, str):
                logger.warning("Invalid chatbot answer format, retrying...")
                continue

            if ("not available" in answer or "not explicitly" in answer) and "email" not in label.lower():
                logger.warning("Chatbot returned 'not available', retrying...")
                continue

            return answer.strip()

        except Exception as e:
            logger.warning(f"Chatbot exception: {e}, retrying...")

    raise Exception(f"Chatbot failed for '{label}' after {retries} retries")


def fill_easy_apply_form(page, user_id, job_id) -> bool:
    """Fill all steps of the LinkedIn Easy Apply modal and submit."""
    logger.info("Starting Easy Apply form processing...")
    retry = 0
    resume_path = _get_resume_path_by_user_id(user_id)

    while True:
        # Ensure the form step is visible
        try:
            step = page.locator("form")
            if step.count() > 0:
                step.wait_for(state="visible", timeout=10_000)
        except Exception as e:
            raise Exception(f"Form modal did not appear: {e}")

        wrappers = step.locator("div[data-test-form-element], div.fb-dash-form-element")
        total = wrappers.count()

        # ── Resume upload ─────────────────────────────────────────────────────
        try:
            resume_label = page.locator(
                "label.jobs-document-upload__upload-button:has-text('Upload resume'), "
                "label.jobs-document-upload__upload-button:has-text('تحميل السيرة الذاتية')"
            )
            if resume_label.count() > 0:
                upload_section = resume_label.nth(0).locator("..")
                uploaded = upload_section.locator(
                    "div.jobs-document-upload-redesign-card__container"
                    ":has(p[class*='jobs-document-upload-redesign-card__header'])"
                )
                if uploaded.first.count() == 0:
                    if not resume_path or not os.path.exists(resume_path):
                        raise FileNotFoundError(f"Resume not found at: {resume_path}")
                    file_input = resume_label.evaluate_handle("label => label.nextElementSibling")
                    file_input.as_element().set_input_files(resume_path)
                    page.wait_for_timeout(3_000)
                    logger.info(f"Resume uploaded: {resume_path}")
                else:
                    logger.info("Resume already uploaded — skipping.")
        except Exception as e:
            logger.error(f"Resume handler error: {e}")

        # ── Image / photo upload ──────────────────────────────────────────────
        try:
            # Broad selector: any upload label on the page (photo, profile picture, etc.)
            image_labels = page.locator("label.jobs-document-upload__upload-button")
            for i in range(image_labels.count()):
                label_el    = image_labels.nth(i)
                file_input  = label_el.evaluate_handle("el => el.nextElementSibling")
                input_el    = file_input.as_element()
                if not input_el:
                    continue
                accept_attr = (input_el.get_attribute("accept") or "").lower()

                # Only handle image-type inputs here
                if not any(x in accept_attr for x in ["image", ".jpg", ".jpeg", ".png", ".gif"]):
                    continue

                parent   = label_el.locator("..")
                existing = parent.locator("img, div.jobs-document-upload-redesign-card__container")
                if existing.count() > 0:
                    continue

                if not IMAGE_PATH or not os.path.exists(IMAGE_PATH):
                    logger.warning(f"Photo/image field found but IMAGE_PATH not set — skipping: {IMAGE_PATH}")
                    continue

                input_el.set_input_files(IMAGE_PATH)
                page.wait_for_timeout(2_000)
                logger.info(f"Image uploaded: {IMAGE_PATH}")
        except Exception as e:
            logger.error(f"Image upload error: {e}")

        # ── Generic document upload (portfolio, evidence of skill, etc.) ──────
        try:
            all_upload_labels = page.locator("label.jobs-document-upload__upload-button")
            for i in range(all_upload_labels.count()):
                label_el   = all_upload_labels.nth(i)
                label_text = (label_el.text_content() or "").strip().lower()

                # Skip resume and image labels — already handled above
                if "upload resume" in label_text or "تحميل السيرة الذاتية" in label_text:
                    continue

                file_input = label_el.evaluate_handle("el => el.nextElementSibling")
                input_el   = file_input.as_element()
                if not input_el:
                    continue
                accept_attr = (input_el.get_attribute("accept") or "").lower()

                # Only document uploads (PDF, DOC, etc.) — skip image-only inputs
                if "image" in accept_attr and not any(x in accept_attr for x in ["pdf", "doc", "rtf", "odt"]):
                    continue

                # Skip if already uploaded
                parent   = label_el.locator("..")
                existing = parent.locator("div.jobs-document-upload-redesign-card__container")
                if existing.count() > 0:
                    continue

                if resume_path and os.path.exists(resume_path):
                    input_el.set_input_files(resume_path)
                    page.wait_for_timeout(2_000)
                    logger.info(f"Portfolio/document field '{label_text[:60]}' filled with resume: {resume_path}")
                else:
                    logger.warning(f"Portfolio/document field found but resume missing at: {resume_path}")
        except Exception as e:
            logger.error(f"Generic document upload error: {e}")

        # ── Form fields ───────────────────────────────────────────────────────
        for i in range(total):
            wrapper = wrappers.nth(i)

            # Get field label
            label = ""
            if wrapper.locator("label").count() > 0:
                raw = wrapper.locator("label").first.text_content()
                if raw:
                    label = raw.strip().lower()
            if not label:
                fld = wrapper.locator("input, select, textarea").first
                raw = (
                    (fld.get_attribute("aria-label") or "")
                    or (fld.get_attribute("placeholder") or "")
                )
                label = raw.strip().lower()

            if not label:
                continue

            try:
                answer = ask_chatbot(label, user_id)
            except Exception as e:
                raise Exception(f"Chatbot error for '{label}': {e}")

            # ── Date range dropdowns ──────────────────────────────────────────
            if wrapper.locator("select").count() > 0 and any(
                kw in label for kw in ("date", "dates", "attended", "employment")
            ):
                try:
                    selects      = wrapper.locator("select")
                    select_count = selects.count()

                    if 2 <= select_count <= 4:
                        norm    = str(answer).replace("to", "-").replace("TO", "-").replace("–", "-").replace("—", "-")
                        pattern = r"(?:(\d{1,2})[\/\-](\d{4}))|([A-Za-z]+)\s+(\d{4})|(\d{4})"
                        matches = re.findall(pattern, norm)

                        months, years = [], []
                        for m in matches:
                            mm, yyyy1, month_name, yyyy2, yyyy3 = m
                            if mm and yyyy1:
                                months.append(mm); years.append(yyyy1)
                            elif month_name and yyyy2:
                                try:
                                    months.append(str(datetime.strptime(month_name[:3], "%b").month))
                                    years.append(yyyy2)
                                except Exception:
                                    pass
                            elif yyyy3:
                                months.append(""); years.append(yyyy3)

                        if years:
                            from_month = months[0] if months else "1"
                            from_year  = years[0]
                            to_month   = months[1] if len(months) > 1 and months[1] else "12"
                            to_year    = years[1]  if len(years)  > 1 else str(datetime.now().year)

                            selects.nth(0).select_option(str(int(from_month)))
                            page.wait_for_timeout(300)
                            selects.nth(1).select_option(str(from_year))
                            page.wait_for_timeout(300)
                            if select_count >= 4:
                                selects.nth(2).select_option(str(int(to_month)))
                                page.wait_for_timeout(300)
                                selects.nth(3).select_option(str(to_year))
                                page.wait_for_timeout(300)

                            logger.info(f"Date range filled: {from_month}/{from_year} → {to_month}/{to_year}")
                            continue
                except Exception as e:
                    logger.error(f"Date dropdown error: {e}")
                    continue

            # ── Regular dropdown ──────────────────────────────────────────────
            if wrapper.locator("select").count() > 0:
                if label and any(kw in label for kw in ("country code", "name", "email")):
                    continue
                dropdown = wrapper.locator("select").first
                try:
                    dropdown.select_option(value=answer)
                    logger.info(f"Dropdown '{label}' → '{answer}'")
                except Exception:
                    options = dropdown.locator("option")
                    if options.count() >= 3:
                        dropdown.select_option(value=options.nth(2).get_attribute("value"))
                        logger.warning(f"Dropdown '{label}': no match — defaulted to 3rd option")
                    else:
                        logger.error(f"Dropdown '{label}': fewer than 3 options — skipping")
                continue

            # ── Radio buttons ─────────────────────────────────────────────────
            radios = wrapper.locator("input[type='radio']")
            if radios.count() > 0:
                answer_norm = "yes" if answer in ("True", "true", "yes", "Yes") else "no"
                matched = False
                for j in range(radios.count()):
                    option = radios.nth(j)
                    option_text = (option.locator("xpath=..").text_content() or "").strip().lower()
                    if answer_norm in option_text:
                        option.check(force=True)
                        logger.info(f"Radio '{label}' → '{option_text}'")
                        matched = True
                        break
                if not matched:
                    radios.first.check(force=True)
                    logger.warning(f"Radio '{label}': no match — defaulted to first option")
                continue

            # ── Checkboxes ────────────────────────────────────────────────────
            checkboxes = wrapper.locator("input[type='checkbox']")
            if checkboxes.count() > 0:
                for j in range(checkboxes.count()):
                    cb     = checkboxes.nth(j)
                    cb_label = (cb.locator("xpath=..").text_content() or "").strip().lower()
                    if "False" in answer or "No" in answer:
                        continue
                    elif "True" in answer or "Yes" in answer:
                        cb.check(force=True)
                        logger.info(f"Checkbox '{cb_label}' checked (Yes/True answer)")
                    elif any(kw in cb_label for kw in ("consent", "agree", "i accept", "authorize")):
                        cb.check(force=True)
                        logger.info(f"Checkbox '{cb_label}' checked (consent keyword)")
                    elif answer.lower() in cb_label or cb_label in answer.lower():
                        cb.check(force=True)
                        logger.info(f"Checkbox '{cb_label}' checked (matched answer)")
                    else:
                        cb.check(force=True)
                        logger.info(f"Checkbox '{cb_label}' checked (fallback)")

            # ── Text / email / tel / textarea ─────────────────────────────────
            fld_locator = wrapper.locator(
                'input[type="text"], input[type="tel"], input[type="email"], textarea'
            )
            if fld_locator.count() > 0:
                fld = fld_locator.first
                if "phone" not in label and "mobile phone" not in label:
                    field_id = fld.get_attribute("id") or ""
                    if "number" in field_id or "-numeric" in field_id:
                        try:
                            answer = str(int(float(answer)))
                        except Exception:
                            answer = "1"

                fld.fill(answer)
                logger.info(f"Text '{label}' → '{answer}'")

                if "location" in label or "city" in label:
                    try:
                        suggestion = page.locator("div[role='listbox'] div[role='option']").first
                        suggestion.wait_for(state="visible", timeout=2_000)
                        suggestion.click()
                    except Exception:
                        logger.warning("No autocomplete suggestion appeared")
                continue

        # ── Submit ────────────────────────────────────────────────────────────
        submit_btn = page.locator("button:has-text('Submit application')")
        if submit_btn.count() > 0:
            submit_btn.first.click(force=True)
            try:
                page.wait_for_selector("h3.jpac-modal-header.t-20.t-bold", timeout=15_000)
                logger.info("Application submitted successfully.")
                return True
            except PlaywrightTimeoutError:
                raise Exception("Submission confirmation not detected within timeout")

        # ── Navigate to next step ─────────────────────────────────────────────
        if retry >= 10:
            _update_job_status(job_id, JOB_STATUS_CLOSED)
            raise Exception("Max form retries reached — skipping job")
        elif _navigation_button(page):
            retry += 1
            continue
        else:
            raise Exception("Navigation button not found — skipping job")


def _navigation_button(page, retry: int = 0) -> bool:
    """Click the Next / Continue / Review button. Returns True if found."""
    try:
        next_btn = page.locator(
            "button[aria-label*='next step' i], "
            "button[aria-label*='continue' i], "
            "button:has-text('Next'), "
            "button:has-text('Continue'), "
            "button[aria-label*='الاستمرار'], "
            "button:has-text('التالي'), "
            "button:has-text('متابعة')"
        )
        if next_btn.count() > 0:
            next_btn.first.click(force=True)
            logger.info("Clicked Next.")
            return True

        review_btn = page.locator(
            "button[aria-label*='Review your application'], "
            "span.artdeco-button__text:text-is('Review')"
        )
        if review_btn.count() > 0 and review_btn.first.is_visible():
            review_btn.first.click(force=True)
            logger.info("Clicked Review.")
            return True

        return False
    except Exception as e:
        logger.error(f"Navigation button error: {e}")
        retry += 1
        if retry <= 10:
            return _navigation_button(page, retry)
        return False


# ── Job processing helpers ────────────────────────────────────────────────────

def _get_resume_path_by_user_id(user_id) -> str:
    """Resolve resume path using user_id (int). Used inside form-filling.
    Runs ORM in a thread to avoid SynchronousOnlyOperation inside sync_playwright.
    """
    from django.contrib.auth.models import User

    def _do():
        try:
            user = User.objects.get(pk=user_id)
            return _get_resume_path(user)
        except Exception as e:
            logger.warning(f"Could not resolve resume path for user {user_id}: {e}")
            return ""

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        return ex.submit(_do).result()


def _safe_goto(page, url: str, timeout: int = 20_000, wait_until: str = "domcontentloaded", retries: int = 1) -> bool:
    """Navigate with retry. Returns True on success."""
    for attempt in range(retries + 1):
        try:
            try:
                page.evaluate("window.stop()")
                page.wait_for_timeout(500)
            except Exception:
                pass
            page.goto(url, timeout=min(timeout, 20_000), wait_until=wait_until)
            return True
        except PlaywrightTimeoutError:
            if attempt == retries:
                return False
            page.wait_for_timeout(1_000)
        except Exception as e:
            if attempt == retries:
                return False
            page.wait_for_timeout(1_000)
    return False


def _process_single_job(page, job: dict, user_id) -> dict:
    """Load one job page and attempt Easy Apply. Returns a result dict."""
    job_id    = job.get("id")
    job_title = job.get("job_title", "Unknown")
    job_url   = job.get("job_url", "")

    result = {"job_id": job_id, "job_title": job_title, "status": "", "error": None}

    if not job_id:
        result.update(status="invalid", error="Missing job id")
        return result

    logger.info(f"Loading: {job_title} — {job_url}")
    if not _safe_goto(page, job_url, timeout=20_000, retries=1):
        result.update(status=JOB_STATUS_RETRY, error="Navigation timeout")
        _update_job_status(job_id, JOB_STATUS_RETRY)
        return result

    try:
        page.wait_for_load_state("domcontentloaded", timeout=5_000)
    except Exception:
        pass
    page.wait_for_timeout(8_000)

    # Already applied?
    if page.get_by_text("Application submitted", exact=True).count() > 0:
        _update_job_status(job_id, JOB_STATUS_APPLIED)
        result["status"] = JOB_STATUS_APPLIED
        return result

    # Job closed?
    if page.locator("div", has_text="No longer accepting applications").count() > 0:
        _update_job_status(job_id, JOB_STATUS_CLOSED)
        result["status"] = JOB_STATUS_CLOSED
        return result

    # Click Easy Apply
    if click_easy_apply_button(page):
        # Check for LinkedIn's account-level daily limit modal
        if page.locator(
            "h2:has-text('Easy Apply limit reached'), h3:has-text('Easy Apply limit reached')"
        ).count() > 0:
            try:
                page.locator("button:has-text('Got it')").first.click(timeout=2_000)
            except Exception:
                pass
            _update_job_status(job_id, JOB_STATUS_RETRY)
            result.update(status=JOB_STATUS_RETRY, error="LinkedIn Easy Apply daily limit reached")
            raise EasyApplyLimitReachedError("LinkedIn Easy Apply daily limit reached")

        try:
            if fill_easy_apply_form(page, user_id, job_id):
                _update_job_status(job_id, JOB_STATUS_APPLIED)
                result["status"] = JOB_STATUS_APPLIED
            else:
                _update_job_status(job_id, JOB_STATUS_RETRY)
                result["status"] = JOB_STATUS_RETRY
        except Exception as e:
            logger.error(f"Form error for job {job_id}: {str(e)[:120]}")
            _update_job_status(job_id, JOB_STATUS_RETRY)
            result.update(status=JOB_STATUS_RETRY, error=str(e)[:120])
    else:
        logger.warning(f"Easy Apply button not found for job {job_id} — marking as direct-apply")
        _update_job_status(job_id, JOB_STATUS_RETRY)
        result["status"] = JOB_STATUS_RETRY

    return result


# ── Main entry point ──────────────────────────────────────────────────────────

def apply_easy_jobs_for_user(user) -> list:
    """
    Main entry point called by the `run_scraper_for_single_user` Celery task.

    Flow:
      1. Check daily limit (EASY_APPLY_DAILY_LIMIT, default 40).
      2. Fetch pending Easy Apply jobs from DB.
      3. Create/reuse Steel browser session.
      4. Log in to LinkedIn (skip if already authenticated via profile).
      5. Process each job: load page → click Easy Apply → fill form → submit.
      6. Update job statuses in DB.

    Returns:
      List of result dicts: [{"job_id", "job_title", "status", "error"}, ...]

    Raises:
      RuntimeError: if LinkedIn credentials are missing.
    """
    # ── Daily limit check ─────────────────────────────────────────────────────
    applied_today = _applied_today_count(user)
    if applied_today >= EASY_APPLY_DAILY_LIMIT:
        logger.info(
            f"Daily limit of {EASY_APPLY_DAILY_LIMIT} reached ({applied_today} applied today) — skipping",
            extra={"user_id": user.pk},
        )
        return []

    remaining_quota = EASY_APPLY_DAILY_LIMIT - applied_today

    # ── Fetch jobs ────────────────────────────────────────────────────────────
    jobs = _get_easy_apply_jobs(user)
    if not jobs:
        logger.info("No pending Easy Apply jobs.", extra={"user_id": user.pk})
        return []

    jobs = jobs[:remaining_quota]  # never exceed today's quota
    logger.info(
        f"Processing {len(jobs)} Easy Apply job(s) "
        f"({applied_today}/{EASY_APPLY_DAILY_LIMIT} applied today)",
        extra={"user_id": user.pk},
    )

    # ── LinkedIn credentials ──────────────────────────────────────────────────
    email, password = _get_linkedin_credentials(user)
    if not email or not password:
        raise RuntimeError(f"No LinkedIn credentials for user {user.pk}")

    # ── Steel session (commented out — using local Playwright) ───────────────
    # steel_client, session = _create_or_load_session(user)

    # ── Local Playwright browser ──────────────────────────────────────────────
    results = []

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=False)
            context = browser.new_context(
                locale="en-US",
                extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
            )
            page = context.new_page()
            page.wait_for_timeout(3_000)

            # ── Initial login check ───────────────────────────────────────────
            # Navigate to the feed, wait for it to settle, then check the URL.
            page.goto("https://www.linkedin.com/login/", wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_timeout(3_000)

            if "login" in page.url or "/feed/" not in page.url:
                logger.info("Not logged in — logging in.", extra={"user_id": user.pk})
                login_linkedin(page, email, password)
                page.wait_for_timeout(2_000)
                if "/feed/" not in page.url:
                    raise RuntimeError("Not on LinkedIn feed after login — aborting job processing")
            else:
                logger.info("Already logged in — on feed.", extra={"user_id": user.pk})

            logger.info("Confirmed on LinkedIn feed — starting job processing.", extra={"user_id": user.pk})

            for i, job in enumerate(jobs, 1):
                logger.info(f"[{i}/{len(jobs)}] {job.get('job_title')}", extra={"user_id": user.pk})

                try:
                    result = _process_single_job(page, job, user.pk)
                except EasyApplyLimitReachedError:
                    logger.warning(
                        "LinkedIn Easy Apply daily limit reached — stopping all remaining jobs.",
                        extra={"user_id": user.pk},
                    )
                    break

                # After each job, check if LinkedIn redirected us to a login page.
                # This catches mid-session logouts without navigating to /feed/ every time.
                current_url = page.url.lower()
                if "login" in current_url or "authwall" in current_url or "checkpoint" in current_url:
                    logger.warning("Session expired mid-run — re-logging in.", extra={"user_id": user.pk})
                    login_linkedin(page, email, password)
                    page.wait_for_timeout(2_000)
                    if "feed" not in page.url.lower():
                        logger.error("Re-login failed — aborting remaining jobs.", extra={"user_id": user.pk})
                        break

                results.append(result)
                page.wait_for_timeout(2_000)

            logger.info(
                f"Easy Apply complete: {len(results)} job(s) processed",
                extra={"user_id": user.pk},
            )
            browser.close()

    except LoginBlockedError as e:
        logger.warning(f"Login blocked for user {user.pk} — skipping: {e}",
                       extra={"user_id": user.pk})
        # Do not re-raise
    except Exception as e:
        logger.error(f"Easy Apply session error: {e}", extra={"user_id": user.pk})
        raise
    finally:
        # Steel session release commented out — using local Playwright
        # try:
        #     steel_client.sessions.release(session.id)
        #     logger.info("Steel session released.")
        # except Exception as e:
        #     logger.warning(f"Failed to release Steel session: {e}")
        pass

    return results
