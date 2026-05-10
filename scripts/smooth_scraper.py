"""
smooth.sh API Key Scraper
=========================
Automates the full sign-in flow for app.smooth.sh:
  1. Creates a dedicated cPanel email account to use for sign-up
  2. Submits that email to trigger a magic link
  3. Reads the new inbox via IMAP to extract the magic link
  4. Navigates to the magic link in a browser
  5. Fills in the organization name dialog (if it appears)
  6. Extracts and prints the API key

Browser:
  Defaults to Google Chrome (channel="chrome").
  To switch browsers, see the BROWSER SELECTION section in main().

Configuration:
  All IMAP / cPanel credentials are read from Django settings (no extra env vars
  needed beyond what is already in .env):
    IMAP_HOST, IMAP_PORT           - IMAP server  (settings.py lines 216-217)
    EMAIL_HOST_PASSWORD            - IMAP password for the new account
    DOMAIN_NAME                    - cPanel domain used when creating the email
    CPANEL_URL, CPANEL_USERNAME,
    CPANEL_API_TOKEN               - cPanel API credentials

  Optional env vars:
    SMOOTH_EMAIL         - Full email to create (default: smooth_<timestamp>@DOMAIN_NAME)
    SMOOTH_EMAIL_PASSWORD- Password for the new email (default: random 16-char string)
    ORG_NAME             - Organization name for the onboarding dialog (default: HireOne)
    HEADLESS             - "true" to run browser headlessly (default: false)

Usage:
  pip install playwright
  playwright install chrome          # installs Google Chrome via Playwright
  python scripts/smooth_scraper.py
"""

import sys
import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

import imaplib
import email as email_lib
from email.header import decode_header
import re
import secrets
import string
import time
import requests

def create_email_account(email: str , password:str ) -> bool:
    """
    Create an email account using cPanel API.
    """
    try:
        payload = {
            "email": email,
            "password": password,
            "domain": os.getenv("DOMAIN_NAME"),
            "quota": 0  # Set to 0 for unlimited quota
        }

        headers = {
            "Authorization": f"cpanel {os.getenv('CPANEL_USERNAME')}:{os.getenv('CPANEL_API_TOKEN')}"
        }
        print(os.getenv("CPANEL_URL"))
        response = requests.post(os.getenv("CPANEL_URL"), json=payload, headers=headers)
        
        if response.status_code == 200:
            print(f"Email account created successfully: {email}")
            return True
        else:
            print(f"Failed to create email account: {response.text}")
            return False
    except Exception as e:
        print(f"Error creating email account: {str(e)}")
        return False
 

# ── Configuration ─────────────────────────────────────────────────────────────

def _random_password(length: int = 16) -> str:
    """Generate a random alphanumeric password."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def get_config() -> dict:
    domain = os.getenv("DOMAIN_NAME")
    timestamp = int(time.time())

    # Email and password are always auto-generated — never read from .env
    smooth_email = f"alaalawdi_{timestamp}@{domain}"
    smooth_password = _random_password()
    
    return {
        "smooth_email": smooth_email,
        "smooth_password": smooth_password,
        "imap_host": os.getenv("IMAP_HOST"),
        "imap_port": os.getenv("IMAP_PORT"),
        "imap_password": smooth_password,
        "org_name": os.environ.get("ORG_NAME", "HireOne"),
        "headless": os.environ.get("HEADLESS", "false").lower() == "true",
    }


# ── Step 1: Create cPanel email account ───────────────────────────────────────

def create_smooth_email(email: str, password: str) -> None:
    """Create a dedicated cPanel email account for the smooth.sh sign-up."""
    print(f"[1/6] Creating email account: {email}")
    success = create_email_account(email, password)
    if not success:
        raise RuntimeError(f"Failed to create cPanel email account: {email}")
    print("    Email account created successfully.")


# ── Step 2: Submit email to smooth.sh ─────────────────────────────────────────

def submit_email(page, email_addr: str) -> None:
    """Navigate to smooth.sh and submit the email address."""
    print(f"[2/6] Opening app.smooth.sh and submitting email: {email_addr}")
    page.goto("https://app.smooth.sh/")
    page.wait_for_load_state("networkidle")

    email_input = page.get_by_placeholder("Your email address")
    email_input.wait_for(state="visible", timeout=15000)
    email_input.fill(email_addr)

    continue_btn = page.get_by_role("button", name=re.compile("Continue with Email", re.IGNORECASE))
    continue_btn.click()
    print("    Email submitted. Waiting for magic link in inbox...")


# ── Step 3: Poll IMAP inbox for the magic link ────────────────────────────────

def fetch_magic_link(email_addr: str, password: str, timeout: int = 120) -> str:
    """
    Poll the new email's IMAP inbox until the smooth.sh magic link arrives.
    Uses the same IMAP_HOST / IMAP_PORT from Django settings, but logs in
    with the newly created account's credentials.
    """
    imap_host = os.getenv("IMAP_HOST")
    imap_port = os.getenv("IMAP_PORT")

    print(f"[3/6] Polling IMAP inbox ({imap_host}) for magic link...")

    deadline = time.time() + timeout
    poll_interval = 5

    while time.time() < deadline:
        try:
            mail = imaplib.IMAP4_SSL(imap_host, imap_port)
            mail.login(email_addr, password)
            mail.select("INBOX")

            # Primary search: unseen sign-in emails
            _, data = mail.search(None, '(UNSEEN SUBJECT "Sign in")')
            ids = data[0].split()

            if not ids:
                # Fallback: any unseen email from smooth.sh
                _, data = mail.search(None, '(UNSEEN FROM "smooth.sh")')
                ids = data[0].split()

            for msg_id in reversed(ids):  # newest first
                _, msg_data = mail.fetch(msg_id, "(RFC822)")
                raw = msg_data[0][1]
                msg = email_lib.message_from_bytes(raw)

                body = _extract_body(msg)
                link = _extract_magic_link(body)
                if link:
                    mail.logout()
                    print("    Magic link found.")
                    return link

            mail.logout()

        except imaplib.IMAP4.error as exc:
            print(f"    IMAP error: {exc}. Retrying in {poll_interval}s...")

        remaining = int(deadline - time.time())
        print(f"    No magic link yet. Retrying in {poll_interval}s... ({remaining}s remaining)")
        time.sleep(poll_interval)

    raise TimeoutError(f"Magic link not received within {timeout} seconds.")


def _extract_body(msg) -> str:
    """Return the plain-text or HTML body from an email message."""
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition", ""))
            if content_type == "text/plain" and "attachment" not in content_disposition:
                try:
                    charset = part.get_content_charset() or "utf-8"
                    body = part.get_payload(decode=True).decode(charset, errors="replace")
                    break
                except Exception:
                    pass
        if not body:
            # HTML fallback
            for part in msg.walk():
                if part.get_content_type() == "text/html":
                    try:
                        charset = part.get_content_charset() or "utf-8"
                        body += part.get_payload(decode=True).decode(charset, errors="replace")
                    except Exception:
                        pass
    else:
        try:
            charset = msg.get_content_charset() or "utf-8"
            body = msg.get_payload(decode=True).decode(charset, errors="replace")
        except Exception:
            body = str(msg.get_payload())
    return body


def _extract_magic_link(body: str) -> str | None:
    """Extract the smooth.sh magic link URL from the email body."""
    pattern = r'https://app\.smooth\.sh/api/auth/callback/email\?[^\s"\'<>]+'
    match = re.search(pattern, body)
    if match:
        url = match.group(0)
        url = url.replace("&amp;", "&")
        return url
    return None


# ── Step 4: Visit the magic link ──────────────────────────────────────────────

def visit_magic_link(page, magic_link: str) -> None:
    """Navigate to the magic link URL to complete sign-in."""
    print("[4/6] Visiting magic link...")
    page.goto(magic_link)
    page.wait_for_load_state("networkidle")


# ── Step 5: Handle optional org-name dialog ───────────────────────────────────

def handle_org_dialog(page, org_name: str) -> None:
    """Fill in the organization name dialog if it appears after sign-in."""
    print("[5/6] Checking for organization name dialog...")

    org_input = page.locator("#organization")
    try:
        org_input.wait_for(state="visible", timeout=5000)
        print(f"    Dialog found. Filling in org name: {org_name}")
        org_input.fill(org_name)

        submit_btn = page.get_by_role("button", name=re.compile("Continue", re.IGNORECASE))
        submit_btn.click()
        page.wait_for_load_state("networkidle")
        print("    Organization name submitted.")
    except Exception:
        print("    No organization dialog found — skipping.")


# ── Step 6: Extract and save API key ──────────────────────────────────────────

def extract_api_key(page) -> str:
    """Reveal and return the full API key from the dashboard."""
    print("[6/6] Extracting API key from dashboard...")

    page.locator(".font-mono").first.wait_for(state="visible", timeout=15000)

    # Clipboard API hangs in CDP/Steel context -- use eye button to reveal key directly
    eye_btn = page.locator("button:has(.lucide-eye)").first
    eye_btn.wait_for(state="visible", timeout=5000)
    eye_btn.click()
    time.sleep(0.5)

    revealed = page.locator(".font-mono").first.inner_text()
    return revealed.strip()


def save_api_key(api_key: str) -> None:
    """Write the API key to .smooth_api_key at the repo root."""
    output_path = os.path.join(os.path.dirname(__file__), "..", ".smooth_api_key")
    output_path = os.path.normpath(output_path)
    with open(output_path, "w") as f:
        f.write(api_key + "\n")
    print(f"    API key saved to: {output_path}")


# ── Programmatic entry point (called from Celery task) ────────────────────────

def run_for_user(
    user_id: int,
    headless: bool = True,
) -> tuple:
    """
    Provision a Smooth.sh account for a given Django user.

    Creates a dedicated cPanel email address, signs up on smooth.sh via
    browser automation, and returns the resulting API key.

    Args:
        user_id:  Django User PK — used to generate a unique email address.
        org_name: Organization name shown in the smooth.sh onboarding dialog.
        headless: Run Chrome in headless mode (True for server/Celery use).

    Returns:
        (smooth_email, smooth_password, api_key) — all strings.

    Raises:
        RuntimeError: if cPanel email creation fails.
        TimeoutError: if the magic link is not received in time.
    """
    from playwright.sync_api import sync_playwright
    from steel import Steel

    domain = os.getenv("DOMAIN_NAME")
    timestamp = int(time.time())

    try:
        from django.contrib.auth.models import User as DjangoUser
        user_obj = DjangoUser.objects.get(pk=user_id)
        full_name = f"{user_obj.first_name} {user_obj.last_name}".strip()
        if full_name:
            base_name = re.sub(r'[^a-z0-9]+', '_', full_name.lower()).strip('_')
        elif user_obj.email:
            base_name = re.sub(r'[^a-z0-9]+', '_', user_obj.email.split('@')[0].lower()).strip('_')
        else:
            base_name = "user"
    except Exception:
        base_name = "user"

    smooth_email    = f"{base_name}_{timestamp}@{domain}"
    smooth_password = _random_password()

    # Step 1: create the cPanel email account
    create_smooth_email(smooth_email, smooth_password)

    # Steps 2-6: browser automation via Steel
    steel_client = Steel(steel_api_key=os.getenv("STEEL_API_KEY"))
    steel_session = steel_client.sessions.create(use_proxy=False, timeout=300_000)  # 5 min
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(
                f"wss://connect.steel.dev?apiKey={os.getenv('STEEL_API_KEY')}&sessionId={steel_session.id}"
            )
            context = browser.contexts[0]
            context.set_extra_http_headers({"Accept-Language": "en-US,en;q=0.9"})
            page = context.pages[0] if context.pages else context.new_page()
            try:
                submit_email(page, smooth_email)
                magic_link = fetch_magic_link(smooth_email, smooth_password)
                visit_magic_link(page, magic_link)
                handle_org_dialog(page, base_name)
                api_key = extract_api_key(page)
                return smooth_email, smooth_password, api_key
            finally:
                browser.close()
    finally:
        try:
            steel_client.sessions.release(steel_session.id)
        except Exception:
            pass


# ── CLI entry point ───────────────────────────────────────────────────────────

def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[ERROR] playwright is not installed.")
        print("  Run: pip install playwright && playwright install chrome")
        sys.exit(1)

    config = get_config()
    headless = config["headless"]
    org_name = config["org_name"]

    # Steps 2-6: browser automation
    with sync_playwright() as pw:
        # ── BROWSER SELECTION ──────────────────────────────────────────────────
        # Default: Google Chrome (must be installed on the machine).
        # Run once to register it with Playwright: `playwright install chrome`
        browser = pw.chromium.launch(channel="chrome", headless=headless)

        # ── To switch to a different browser, comment out the line above and
        #    uncomment one of the alternatives below: ──────────────────────────

        # Chromium (Playwright's built-in open-source browser — lightest option):
        #   playwright install chromium
        # browser = pw.chromium.launch(headless=headless)

        # Firefox:
        #   playwright install firefox
        # browser = pw.firefox.launch(headless=headless)

        # WebKit (Safari engine, macOS/Linux only):
        #   playwright install webkit
        # browser = pw.webkit.launch(headless=headless)

        # Microsoft Edge:
        #   playwright install msedge
        # browser = pw.chromium.launch(channel="msedge", headless=headless)

        # Remote browser / LightPanda via CDP (set LIGHTPANDA_CDP_URL in .env):
        # browser = pw.chromium.connect_over_cdp(
        #     os.environ.get("LIGHTPANDA_CDP_URL", "http://127.0.0.1:9222")
        # )
        # ──────────────────────────────────────────────────────────────────────

        context = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
        page    = context.new_page()

        # Step 1: create a dedicated cPanel email account
        create_smooth_email(config["smooth_email"], config["smooth_password"])

        try:
            submit_email(page, config["smooth_email"])
            magic_link = fetch_magic_link(config["smooth_email"], config["smooth_password"])
            visit_magic_link(page, magic_link)
            handle_org_dialog(page, org_name)
            api_key = extract_api_key(page)

            print("\n" + "=" * 50)
            print(f"  API KEY: {api_key}")
            print("=" * 50 + "\n")

            save_api_key(api_key)

        except TimeoutError as exc:
            print(f"\n[ERROR] {exc}")
            sys.exit(1)
        except Exception as exc:
            print(f"\n[ERROR] Unexpected error: {exc}")
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main()
