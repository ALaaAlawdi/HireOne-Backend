"""
Standalone test: extract li_at + JSESSIONID from an existing Steel browser session.

Usage (from authapi/ directory):
    python test_extract_linkedin_cookies.py <user_id>

What it does:
  1. Loads the user's saved Steel profile ID from the DB.
  2. Creates a Steel session reusing that profile (already logged in to LinkedIn).
  3. Connects via Playwright CDP.
  4. Navigates to linkedin.com and extracts li_at + JSESSIONID cookies.
  5. Prints the result.
"""

import sys
import os
import django
from pathlib import Path

# ── Bootstrap Django ───────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR.parent))

from dotenv import load_dotenv
load_dotenv(BASE_DIR.parent / ".env", override=False)
load_dotenv(BASE_DIR / ".env", override=False)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "authapi.settings.local")
django.setup()

# ── Imports (after Django setup) ───────────────────────────────────────────────
from django.contrib.auth.models import User
from django.conf import settings
from steel import Steel
from playwright.sync_api import sync_playwright

from apps.linkedin.models import SteelProfile
from authapp.easy_apply_jobs import _get_linkedin_credentials


def _get_steel_profile_id(user):
    profile = SteelProfile.objects.filter(user=user).first()
    return profile.profile_id if profile else None


def extract_cookies(user_id: int):
    user = User.objects.get(pk=user_id)
    email, password = _get_linkedin_credentials(user)

    if not email:
        print(f"[ERROR] No LinkedIn credentials found for user {user_id}")
        return

    print(f"[INFO] LinkedIn email: {email}")

    profile_id = _get_steel_profile_id(user)
    steel_client = Steel(steel_api_key=settings.STEEL_API_KEY)

    # Create Steel session, reuse existing profile if available
    session_kwargs = dict(
        use_proxy={"geolocation": {"city": "RIYADH"}},
        solve_captcha=True,
        timeout=300_000,
        persist_profile=True,
    )
    if profile_id:
        session_kwargs["profile_id"] = profile_id
        print(f"[INFO] Reusing Steel profile: {profile_id}")
    else:
        print("[INFO] No saved profile — creating fresh session")

    session = steel_client.sessions.create(**session_kwargs)
    print(f"[INFO] Steel session: {session.id}")

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(
                f"wss://connect.steel.dev?apiKey={settings.STEEL_API_KEY}&sessionId={session.id}"
            )
            context = browser.contexts[0]
            context.set_extra_http_headers({"Accept-Language": "en-US,en;q=0.9"})
            page = context.pages[0] if context.pages else context.new_page()
            page.wait_for_timeout(3_000)

            # Navigate to LinkedIn feed
            page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_timeout(5_000)

            print(f"[INFO] Current URL: {page.url}")

            # Login if not already on feed
            if "login" in page.url or "/feed/" not in page.url:
                print("[INFO] Not logged in — logging in...")
                # Navigate to login page and wait generously for slow Steel proxy
                page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded", timeout=60_000)
                page.wait_for_timeout(5_000)
                print(f"[INFO] Login page URL: {page.url}")

                page.wait_for_selector("input#username", timeout=30_000)
                import random as _r
                page.type("input#username", email, delay=_r.randint(80, 130))
                page.wait_for_timeout(_r.randint(500, 1_000))
                page.type("input#password", password, delay=_r.randint(80, 130))
                page.wait_for_timeout(_r.randint(500, 1_000))
                page.locator("button[type='submit']").click()
                page.wait_for_load_state("domcontentloaded", timeout=60_000)
                page.wait_for_timeout(4_000)
                print(f"[INFO] Post-login URL: {page.url}")

                if "/feed/" not in page.url:
                    print(f"[ERROR] Login failed — current URL: {page.url}")
                    return
                print("[INFO] Login successful")
            else:
                print("[INFO] Already logged in")

            # Extract cookies
            cookies = context.cookies("https://www.linkedin.com")

            li_at      = next((c["value"] for c in cookies if c["name"] == "li_at"), None)
            jsessionid = next((c["value"] for c in cookies if c["name"] == "JSESSIONID"), None)

            print("\n" + "="*60)
            print(f"li_at      = {li_at}")
            print(f"JSESSIONID = {jsessionid}")
            print("="*60)

            if li_at and jsessionid:
                print("\n[SUCCESS] Both cookies extracted successfully.")
            else:
                missing = []
                if not li_at:      missing.append("li_at")
                if not jsessionid: missing.append("JSESSIONID")
                print(f"\n[WARNING] Missing cookies: {', '.join(missing)}")
                print("[INFO] All cookies found on linkedin.com:")
                for c in cookies:
                    print(f"  {c['name']} = {c['value'][:40]}...")

            return {"li_at": li_at, "JSESSIONID": jsessionid}

    finally:
        try:
            steel_client.sessions.release(session.id)
            print("\n[INFO] Steel session released.")
        except Exception as e:
            print(f"[WARN] Could not release session: {e}")


if __name__ == "__main__":
    user_id = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    print(f"[INFO] Extracting LinkedIn cookies for user {user_id}...\n")
    extract_cookies(user_id)
