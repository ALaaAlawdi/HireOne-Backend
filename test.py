"""
Easy Apply test using Incogniton browser + 2captcha CAPTCHA solver.
Usage: set USER_ID and INCOGNITON_PROFILE_ID below, then run:
    python test.py

Requires: TWO_CAPTCHA_API_KEY in .env
"""
import asyncio
import os
import sys
import re
from datetime import datetime

# ── Django setup ──────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "authapi"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "authapi.settings.local")

import django
django.setup()

import dotenv
dotenv.load_dotenv()

from asgiref.sync import sync_to_async
from django.contrib.auth.models import User
from incogniton import IncognitonBrowser
from authapp.easy_apply_jobs import (
    _applied_today_count,
    _get_easy_apply_jobs,
    _get_linkedin_credentials,
    _get_resume_path_by_user_id,
    _update_job_status,
    ask_chatbot,
    EASY_APPLY_DAILY_LIMIT,
    JOB_STATUS_APPLIED,
    JOB_STATUS_CLOSED,
    JOB_STATUS_RETRY,
)

# ── Config — change these ─────────────────────────────────────────────────────
USER_ID               = 11
INCOGNITON_PROFILE_ID = "243ec60d-6692-4f2d-836c-449b201afed1"
# ─────────────────────────────────────────────────────────────────────────────


# ── CAPTCHA solver ────────────────────────────────────────────────────────────

async def solve_captcha(page) -> bool:
    """Detect and solve LinkedIn CAPTCHA via 2captcha. Returns True if solved."""
    api_key = os.getenv("TWO_CAPTCHA_API_KEY")
    if not api_key:
        print("[!] TWO_CAPTCHA_API_KEY not set — skipping CAPTCHA solve")
        return False

    try:
        from twocaptcha import TwoCaptcha
    except ImportError:
        print("[!] 2captcha-python not installed — run: pip install 2captcha-python")
        return False

    try:
        # ── Extract sitekey from page ─────────────────────────────────────────
        sitekey = None

        # Try direct data-sitekey attribute (HCaptcha / ReCaptcha)
        el = page.locator("[data-sitekey]")
        if await el.count() > 0:
            sitekey = await el.first.get_attribute("data-sitekey")

        # Fallback: extract from HCaptcha iframe src
        if not sitekey:
            iframe = page.locator("iframe[src*='hcaptcha']")
            if await iframe.count() > 0:
                src = await iframe.first.get_attribute("src") or ""
                import urllib.parse
                params = urllib.parse.parse_qs(urllib.parse.urlparse(src).query)
                sitekey = (params.get("sitekey") or [None])[0]

        if not sitekey:
            print("[!] CAPTCHA sitekey not found — cannot solve")
            return False

        print(f"[*] Solving HCaptcha via 2captcha (sitekey: {sitekey[:24]}...)")
        solver = TwoCaptcha(api_key)

        # twocaptcha is sync — run in thread so we don't block the event loop
        result = await asyncio.to_thread(
            solver.hcaptcha, sitekey=sitekey, url=page.url
        )
        token = result["code"]
        print("[+] 2captcha returned token")

        # ── Inject token into page ────────────────────────────────────────────
        await page.evaluate(f"""
            document.querySelectorAll('[name="h-captcha-response"]')
                .forEach(el => el.value = '{token}');
            document.querySelectorAll('[name="g-recaptcha-response"]')
                .forEach(el => el.value = '{token}');
        """)

        # Try to click submit/verify button
        for sel in ["button[type='submit']", "input[type='submit']",
                    "button:has-text('Verify')", "button:has-text('Submit')"]:
            btn = page.locator(sel)
            if await btn.count() > 0 and await btn.first.is_visible():
                await btn.first.click()
                break

        await page.wait_for_timeout(4_000)
        print("[+] CAPTCHA solved and submitted")
        return True

    except Exception as e:
        print(f"[!] 2captcha solve failed: {e}")
        return False


# ── Login ─────────────────────────────────────────────────────────────────────

async def check_login_challenges(page, email: str, password: str) -> None:
    """Handle CAPTCHA and email PIN after login form submit."""

    # ── CAPTCHA ───────────────────────────────────────────────────────────────
    captcha_detected = (
        await page.locator("iframe#captcha-internal").count() > 0
        or await page.locator("form#captcha-challenge").count() > 0
        or "captcha" in page.url.lower()
        or (
            await page.locator("h1").count() > 0
            and "security check" in (await page.locator("h1").first.text_content() or "").lower()
        )
    )

    if captcha_detected:
        print("[!] CAPTCHA detected — attempting 2captcha solve...")
        solved = await solve_captcha(page)
        if not solved:
            print("[!] Could not solve CAPTCHA — login may fail")
        await page.wait_for_timeout(3_000)

    # ── Email PIN verification ────────────────────────────────────────────────
    if await page.locator("form#email-pin-challenge").count() > 0:
        print("[!] LinkedIn requesting email PIN — manual intervention needed")

    # ── Wrong password ────────────────────────────────────────────────────────
    alerts = page.locator("div[role='alert']")
    for i in range(await alerts.count()):
        text = (await alerts.nth(i).text_content() or "").lower()
        if "wrong email or password" in text:
            raise RuntimeError("Login failed: wrong email or password")


async def login_linkedin(page, email: str, password: str):
    print("[*] Logging in to LinkedIn...")
    await page.goto("https://www.linkedin.com/login", wait_until="load", timeout=30_000)
    await page.wait_for_selector("input#username", timeout=10_000)
    await page.type("input#username", email, delay=120)
    await page.wait_for_timeout(800)
    await page.type("input#password", password, delay=120)
    await page.wait_for_timeout(800)
    await page.click("button[type='submit']")
    await page.wait_for_timeout(2_000)
    await check_login_challenges(page, email, password)
    try:
        await page.wait_for_load_state("domcontentloaded", timeout=25_000)
    except Exception:
        pass
    print(f"[+] After login URL: {page.url}")


# ── Easy Apply helpers ────────────────────────────────────────────────────────

async def click_easy_apply(page) -> bool:
    for sel in ['button[aria-label="Dismiss"]', 'button[data-test-modal-close-btn]']:
        try:
            btn = page.locator(sel)
            if await btn.count() > 0 and await btn.first.is_visible():
                await btn.first.click(timeout=1500)
        except Exception:
            pass

    for sel in ['a[aria-label*="Easy Apply"]', 'button[aria-label*="Easy Apply"]']:
        btn = page.locator(sel).last
        if await btn.count() == 0:
            continue
        try:
            await btn.wait_for(state="visible", timeout=5_000)
        except Exception:
            continue
        await btn.scroll_into_view_if_needed()
        await btn.hover()
        await page.wait_for_timeout(500)

        for attempt in range(1, 4):
            try:
                await btn.click(timeout=3_000)
            except Exception:
                await btn.click(force=True, timeout=3_000)
            await page.wait_for_timeout(12_000)
            try:
                await page.wait_for_function(
                    """() => {
                        const el = document.elementFromPoint(window.innerWidth/2, window.innerHeight/2);
                        let node = el;
                        for (let i = 0; i < 10; i++) {
                            if (!node || node === document.body) break;
                            if (parseInt(getComputedStyle(node).zIndex) >= 200) return true;
                            node = node.parentElement;
                        }
                        return false;
                    }""",
                    timeout=5_000,
                )
                print(f"  [+] Easy Apply modal opened (attempt {attempt})")
                return True
            except Exception:
                print(f"  [~] Modal not detected (attempt {attempt}/3)")

    print("  [!] Easy Apply button not found")
    return False


async def navigation_button(page) -> bool:
    next_btn = page.locator(
        "button[aria-label*='next step' i], "
        "button[aria-label*='continue' i], "
        "button:has-text('Next'), "
        "button:has-text('Continue'), "
        "button:has-text('Review')"
    )
    if await next_btn.count() > 0:
        await next_btn.first.click(force=True)
        await page.wait_for_timeout(2_000)
        return True
    return False


async def fill_form(page, user_id: int, job_id: int) -> bool:
    resume_path = await sync_to_async(_get_resume_path_by_user_id)(user_id)
    retries = 0

    while True:
        try:
            step = page.locator("form")
            if await step.count() > 0:
                await step.wait_for(state="visible", timeout=10_000)
        except Exception as e:
            raise Exception(f"Form modal did not appear: {e}")

        wrappers = step.locator("div[data-test-form-element], div.fb-dash-form-element")
        total = await wrappers.count()

        # ── Resume upload ─────────────────────────────────────────────────────
        try:
            resume_label = page.locator(
                "label.jobs-document-upload__upload-button:has-text('Upload resume'), "
                "label.jobs-document-upload__upload-button:has-text('تحميل السيرة الذاتية')"
            )
            if await resume_label.count() > 0:
                upload_section = resume_label.nth(0).locator("..")
                uploaded = upload_section.locator(
                    "div.jobs-document-upload-redesign-card__container"
                    ":has(p[class*='jobs-document-upload-redesign-card__header'])"
                )
                if await uploaded.first.count() == 0:
                    if resume_path and os.path.exists(resume_path):
                        file_input = await resume_label.evaluate_handle("label => label.nextElementSibling")
                        await file_input.as_element().set_input_files(resume_path)
                        await page.wait_for_timeout(3_000)
                        print(f"  [+] Resume uploaded: {resume_path}")
        except Exception as e:
            print(f"  [!] Resume upload error: {e}")

        # ── Form fields ───────────────────────────────────────────────────────
        for i in range(total):
            wrapper = wrappers.nth(i)

            label = ""
            if await wrapper.locator("label").count() > 0:
                raw = await wrapper.locator("label").first.text_content()
                if raw:
                    label = raw.strip().lower()
            if not label:
                fld = wrapper.locator("input, select, textarea").first
                raw = (
                    (await fld.get_attribute("aria-label") or "")
                    or (await fld.get_attribute("placeholder") or "")
                )
                label = raw.strip().lower()

            if not label:
                continue

            try:
                answer = await sync_to_async(ask_chatbot)(label, user_id)
            except Exception as e:
                raise Exception(f"Chatbot error for '{label}': {e}")

            # ── Date range dropdowns ──────────────────────────────────────────
            if await wrapper.locator("select").count() > 0 and any(
                kw in label for kw in ("date", "dates", "attended", "employment")
            ):
                try:
                    selects      = wrapper.locator("select")
                    select_count = await selects.count()
                    if 2 <= select_count <= 4:
                        norm    = str(answer).replace("to", "-").replace("–", "-").replace("—", "-")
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
                            await selects.nth(0).select_option(str(int(months[0] if months else "1")))
                            await page.wait_for_timeout(300)
                            await selects.nth(1).select_option(str(years[0]))
                            await page.wait_for_timeout(300)
                            if select_count >= 4:
                                to_month = months[1] if len(months) > 1 and months[1] else "12"
                                to_year  = years[1]  if len(years)  > 1 else str(datetime.now().year)
                                await selects.nth(2).select_option(str(int(to_month)))
                                await page.wait_for_timeout(300)
                                await selects.nth(3).select_option(str(to_year))
                                await page.wait_for_timeout(300)
                        continue
                except Exception as e:
                    print(f"  [!] Date dropdown error: {e}")
                    continue

            # ── Regular dropdown ──────────────────────────────────────────────
            if await wrapper.locator("select").count() > 0:
                if any(kw in label for kw in ("country code", "name", "email")):
                    continue
                dropdown = wrapper.locator("select").first
                try:
                    await dropdown.select_option(value=answer)
                except Exception:
                    options = dropdown.locator("option")
                    if await options.count() >= 3:
                        val = await options.nth(2).get_attribute("value")
                        await dropdown.select_option(value=val)
                continue

            # ── Radio buttons ─────────────────────────────────────────────────
            radios = wrapper.locator("input[type='radio']")
            if await radios.count() > 0:
                answer_norm = "yes" if answer in ("True", "true", "yes", "Yes") else "no"
                matched = False
                for j in range(await radios.count()):
                    option      = radios.nth(j)
                    option_text = (await option.locator("xpath=..").text_content() or "").strip().lower()
                    if answer_norm in option_text:
                        await option.check(force=True)
                        matched = True
                        break
                if not matched:
                    await radios.first.check(force=True)
                continue

            # ── Text / email / tel / textarea ─────────────────────────────────
            fld_locator = wrapper.locator(
                'input[type="text"], input[type="tel"], input[type="email"], textarea'
            )
            if await fld_locator.count() > 0:
                fld = fld_locator.first
                await fld.fill(answer)
                if "location" in label or "city" in label:
                    try:
                        suggestion = page.locator("div[role='listbox'] div[role='option']").first
                        await suggestion.wait_for(state="visible", timeout=2_000)
                        await suggestion.click()
                    except Exception:
                        pass
                continue

        # ── Submit ────────────────────────────────────────────────────────────
        submit_btn = page.locator("button:has-text('Submit application')")
        if await submit_btn.count() > 0:
            await submit_btn.first.click(force=True)
            try:
                await page.wait_for_selector("h3.jpac-modal-header.t-20.t-bold", timeout=15_000)
                print("  [+] Application submitted!")
                return True
            except Exception:
                raise Exception("Submission confirmation not detected")

        # ── Next step ─────────────────────────────────────────────────────────
        if retries >= 10:
            await sync_to_async(_update_job_status)(job_id, JOB_STATUS_CLOSED)
            raise Exception("Max form retries reached")
        elif await navigation_button(page):
            retries += 1
        else:
            raise Exception("Navigation button not found")


async def process_jobs(page, jobs: list, user_id: int, email: str, password: str) -> list:
    results = []
    for i, job in enumerate(jobs, 1):
        job_id    = job["id"]
        job_title = job["job_title"]
        job_url   = job["job_url"]

        print(f"\n[{i}/{len(jobs)}] {job_title}")

        try:
            await page.goto(job_url, wait_until="load", timeout=40_000)
            try:
                await page.wait_for_selector(
                    ".jobs-unified-top-card, .job-view-layout, .jobs-details",
                    timeout=15_000,
                )
            except Exception:
                pass
            await page.wait_for_timeout(3_000)
        except Exception as e:
            print(f"  [!] Navigation failed: {e}")
            await sync_to_async(_update_job_status)(job_id, JOB_STATUS_RETRY)
            results.append({"job_id": job_id, "status": JOB_STATUS_RETRY})
            continue

        if await page.get_by_text("Application submitted", exact=True).count() > 0:
            await sync_to_async(_update_job_status)(job_id, JOB_STATUS_APPLIED)
            results.append({"job_id": job_id, "status": JOB_STATUS_APPLIED})
            print("  [~] Already applied")
            continue

        if await page.locator("div", has_text="No longer accepting applications").count() > 0:
            await sync_to_async(_update_job_status)(job_id, JOB_STATUS_CLOSED)
            results.append({"job_id": job_id, "status": JOB_STATUS_CLOSED})
            print("  [~] Job closed")
            continue

        if await click_easy_apply(page):
            try:
                if await fill_form(page, user_id, job_id):
                    await sync_to_async(_update_job_status)(job_id, JOB_STATUS_APPLIED)
                    results.append({"job_id": job_id, "status": JOB_STATUS_APPLIED})
                else:
                    await sync_to_async(_update_job_status)(job_id, JOB_STATUS_RETRY)
                    results.append({"job_id": job_id, "status": JOB_STATUS_RETRY})
            except Exception as e:
                print(f"  [!] Form error: {e}")
                await sync_to_async(_update_job_status)(job_id, JOB_STATUS_RETRY)
                results.append({"job_id": job_id, "status": JOB_STATUS_RETRY, "error": str(e)})
        else:
            await sync_to_async(_update_job_status)(job_id, JOB_STATUS_RETRY)
            results.append({"job_id": job_id, "status": JOB_STATUS_RETRY})

        url = page.url.lower()
        if any(x in url for x in ("login", "authwall", "checkpoint")):
            print("  [!] Session expired — re-logging in...")
            await login_linkedin(page, email, password)

        await page.wait_for_timeout(2_000)

    return results


# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    user = await sync_to_async(User.objects.get)(pk=USER_ID)
    email, password = await sync_to_async(_get_linkedin_credentials)(user)
    if not email:
        print(f"[!] No LinkedIn credentials for user {USER_ID}")
        return

    applied_today = await sync_to_async(_applied_today_count)(user)
    if applied_today >= EASY_APPLY_DAILY_LIMIT:
        print(f"[!] Daily limit reached: {applied_today}/{EASY_APPLY_DAILY_LIMIT}")
        return

    jobs = await sync_to_async(_get_easy_apply_jobs)(user)
    jobs = jobs[:EASY_APPLY_DAILY_LIMIT - applied_today]

    print(f"[*] User {USER_ID} — {len(jobs)} job(s) to process")
    print(f"[*] Applied today: {applied_today}/{EASY_APPLY_DAILY_LIMIT}")
    print(f"[*] Incogniton profile: {INCOGNITON_PROFILE_ID}")

    browser = IncognitonBrowser(profile_id=INCOGNITON_PROFILE_ID, headless=False)
    pw_browser = await browser.start_playwright()

    try:
        page = await pw_browser.new_page()

        await page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30_000)
        await page.wait_for_timeout(3_000)

        if "feed" not in page.url:
            await login_linkedin(page, email, password)
            if "feed" not in page.url:
                print("[!] Login failed — aborting")
                return
        else:
            print("[+] Already logged in")

        results = await process_jobs(page, jobs, USER_ID, email, password)

        print(f"\n{'='*50}")
        print(f"Done! {len(results)} job(s) processed:")
        for r in results:
            err = f" — {r['error']}" if r.get("error") else ""
            print(f"  job {r['job_id']}: {r['status']}{err}")

    finally:
        await browser.close(pw_browser)


if __name__ == "__main__":
    asyncio.run(main())
