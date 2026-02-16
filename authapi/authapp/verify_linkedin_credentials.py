from playwright.sync_api import sync_playwright
from .logger import setup_logger
import random
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError
from steel import Steel
from django.conf import settings
import requests  # ✅ Added missing import
from .crud.steel_profiles import get_profile_id,  save_profile_id , get_or_create_steel_profile
from django.contrib.auth.models import User

load_dotenv()
steel_client = Steel(steel_api_key=settings.STEEL_API_KEY)
HIREONE_API = settings.HIREONE_API

logger = setup_logger(__name__)


def create_session(proxy_location: str = "RIYADH", solve_cap: bool = True, session_timeout: float = 200000, user_profile_id: str = None,
    persist_profile: bool = False  ):

    if user_profile_id:
        session = steel_client.sessions.create(
                # use_proxy=True,
                use_proxy={
                    "geolocation": {"city": proxy_location}
                },
                # Uncomment to use Steel's proxy network
                solve_captcha=solve_cap,  # Uncomment to enable automatic CAPTCHA solving
                timeout=session_timeout,  # Session timeout in ms,
                # extra_body={
                #     "browserLaunchArgs": [
                #         "--no-sandbox",
                #         "--disable-dev-shm-usage",
                #         "--disable-gpu",
                #         "--disable-extensions",
                #         "--headless=new",
                #         "--remote-allow-origins=*"
                #     ]},
                profile_id=user_profile_id,
                persist_profile=persist_profile,
            )
    else:
        session = steel_client.sessions.create(
                # use_proxy=True,
                use_proxy={
                    "geolocation": {"city": proxy_location}
                },
                # Uncomment to use Steel's proxy network
                solve_captcha=solve_cap,  # Uncomment to enable automatic CAPTCHA solving
                timeout=session_timeout,  # Session timeout in ms,
                # extra_body={
                #     "browserLaunchArgs": [
                #         "--no-sandbox",
                #         "--disable-dev-shm-usage",
                #         "--disable-gpu",
                #         "--disable-extensions",
                #         "--headless=new",
                #         "--remote-allow-origins=*"
                #     ]},
                persist_profile=persist_profile,
            )
    

    return session


# check login if error
def check_login_error(page, user_id=None):  # ✅ added user_id param
    # --- ✅ Check for CAPTCHA challenge ---
    try:
        # Detect main CAPTCHA indicators
        captcha_iframe = page.locator("iframe#captcha-internal")
        captcha_form = page.locator("form#captcha-challenge")
        captcha_heading = page.locator("h1")

        # Determine if CAPTCHA is currently active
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
            logger.warning("⚠️ CAPTCHA challenge detected — please solve it manually in the browser window.")
            solved = False

            # Perform up to 3 checks, every 40 seconds
            for attempt in range(1, 4):
                logger.info(f"⏳ Waiting 40s before check #{attempt} to see if CAPTCHA is solved...")
                page.wait_for_timeout(40000)

                # Re-evaluate CAPTCHA state
                still_has_iframe = captcha_iframe.count() > 0
                still_has_form = captcha_form.count() > 0
                still_has_url = "captcha" in page.url.lower()

                if not (still_has_iframe or still_has_form or still_has_url):
                    solved = True
                    logger.info(f"✅ CAPTCHA solved after {attempt} check(s). Continuing login flow.")
                    break
                else:
                    logger.info(f"🔁 CAPTCHA still visible (attempt {attempt}/3).")

            # Final result
            if not solved:
                logger.warning("⏰ CAPTCHA not solved after 3 checks (~2 minutes). Continuing anyway.")

        else:
            logger.info("✅ No CAPTCHA detected — continuing login flow normally.")

    except Exception as e:
        logger.warning(f"⚠️ CAPTCHA detection error: {e}")

    try:
        form_exists = page.locator("form#email-pin-challenge").count()
        if form_exists == 0:
            logger.info("No email verification form found - continuing login flow ")
        else:
            logger.warning("🔐 LinkedIn is asking for email verification PIN.")

            PIN_INPUT = "#input__email_verification_pin"
            SUBMIT_BTN = "#email-pin-submit-button"

            page.wait_for_selector(PIN_INPUT, timeout=15000)

            page.wait_for_timeout(10000)
            logger.info("⏳ Waiting before fetching verification code...")
            # --- 🔄 Fetch the code automatically from HireOne API (GET version) ---
            if not user_id:
                raise Exception("❌ Missing user_id for verification code fetch")

            endpoint = f"{HIREONE_API}/get-message-code/?user_id={user_id}"  # ✅ fixed variable name
            logger.info(f"🌐 Requesting verification code from {endpoint} ...")
            

            # ✅ internal Django request to HireOne API
            resp = requests.get(endpoint, timeout=100)
            resp.raise_for_status()
            data = resp.json()

            verification_code = data.get("response", {}).get("code")

            logger.info(f"The code {verification_code}")

            if not verification_code:
                raise Exception("No verification code found in HireOne response")

            page.fill(PIN_INPUT, verification_code)
            page.wait_for_timeout(500)
            
            page.click(SUBMIT_BTN)
            page.wait_for_timeout(5000)

            # Wait for response or next page
            logger.info("⏳ Waiting for LinkedIn to process the verification code...")
            page.wait_for_load_state("networkidle", timeout=20000)

            if page.locator("form#email-pin-challenge").count() == 0:
                logger.info("✅ Email verification code accepted.")
            else:
                logger.warning("⚠️ Verification form still visible — might be wrong code or slow page.")
                page.wait_for_timeout(5000)

            return  # IMPORTANT: exit after handling the challenge

    except Exception as e:
        raise Exception(f"Email verification handling failed: {e}")

    # --- Check for wrong email/password error ---
    try:
        alerts = page.locator("div[role='alert']")
        count = alerts.count()
        for i in range(count):
            text = alerts.nth(i).inner_text().strip().lower()
            if "wrong email or password" in text:
                raise Exception("Login failed: Wrong email or password.")
    except TimeoutError:
        pass

    # --- Check for security captcha challenge ---
    try:
        error_locator = page.locator("h1")
        error_locator.wait_for(state="visible", timeout=5000)
        heading_text = error_locator.inner_text().strip()
        if "security check" in heading_text:
            raise Exception("Login failed: Security Captcha Required")
    except TimeoutError:
        pass

    # --- Check for SMS two factor authentication ---
    try:
        error_locator = page.locator("h1")
        error_locator.wait_for(state="visible", timeout=5000)
        heading_text = error_locator.inner_text().strip()
        if "check your linkedin app" in heading_text:
            raise Exception("Login failed: Two Factor SMS Authentication is enabled")
    except TimeoutError:
        pass

    # --- Check for Authenticator App two factor authentication ---
    try:
        error_locator = page.locator("h1")
        error_locator.wait_for(state="visible", timeout=5000)
        heading_text = error_locator.inner_text().strip()
        if "authenticator app" in heading_text:
            raise Exception("Login failed: Two Factor Authentication App is enabled")
    except TimeoutError:
        pass

    return  # --- return and proceed as normal if no error found ---

# login function
def login_linkedin(page, email, password, user_id=None):  # ✅ added user_id param
    try:
        logger.info("Logging in to LinkedIn...")
        page.goto("https://www.linkedin.com/login", wait_until="load")

        page.wait_for_selector("input#username", timeout=10000)
        page.type("input#username", email, delay=random.randint(100, 150))
        page.wait_for_timeout(random.randint(500, 1500))

        page.type("input#password", password, delay=random.randint(100, 150))
        page.wait_for_timeout(random.randint(500, 1500))

        submit_btn = page.locator("button[type='submit']")
        submit_btn.hover()
        page.wait_for_timeout(random.randint(200, 800))
        submit_btn.click()

        page.wait_for_timeout(random.randint(300, 500))

        # ✅ Pass user_id
        check_login_error(page, user_id)

        page.wait_for_load_state("domcontentloaded", timeout=120000)
        logger.info("✅ Login successful.")
        return True
    except Exception as e:
        raise Exception(e)


def safe_release(session):
    try:
        if session:
            steel_client.sessions.release(session.id)
            logger.info("Released Steel session")
    except Exception as e:
        logger.warning(f"Failed to release Steel session: {e}")

def create_or_load_session(user):
    """
    Automatically:
    - Loads existing Steel profile ID
    - Or creates a new session and saves the profile ID
    - Always returns a valid Steel session
    """

    # # 1️⃣ Load profile from DB
    existing_profile_id = get_profile_id(user)

    # 2️⃣ If profile exists → reuse it
    if existing_profile_id:
        logger.info(f"Reusing Steel Profile: {existing_profile_id}")

        session = create_session(
            user_profile_id=existing_profile_id,
            persist_profile=True   # update cookies, auth, etc.
        )

        return session

    # 3️⃣ If no profile → create new one
    logger.info("Creating a new Steel Profile...")

    session = create_session(
        # user_profile_id=None,          # new profile
        persist_profile=True      # persist and upload after session ends
    )

    # 4️⃣ Save the new profile ID in Django
    new_profile_id = session.profileId
    save_profile_id(user, new_profile_id)

    logger.info(f"New profile saved: {new_profile_id}")

    return session

def detect_if_logged_in(page):
    """
    Detect if the LinkedIn session is already authenticated
    using the persisted Steel profile cookies.
    """
    try:
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=60000 )

        # When logged in → feed page loads immediately with profile elements
        if "feed" in page.url:
            # Confirm profile UI exists
            user_icon = page.locator("img.global-nav__me-photo, div.feed-identity-module")
            if user_icon.count() > 0:
                return True
        logger.info("Cant retrive the  context browser")
        return False
    except Exception:
        return False


def test_linkedin_credentials(email, password, user_id):  # ✅ user_id passed through
    # config steel browser

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        raise Exception(f"❌ User with id {user_id} does not exist")

     # 1️⃣ Retrieve saved profile ID (if exists)
    session = create_or_load_session(user=user)
    

    logger.info("test_linkedin_credentials Starting Test Linkedin Credentials")

    with sync_playwright() as p:
        try:
            
            
            browser = p.chromium.connect_over_cdp(
                f"wss://connect.steel.dev?apiKey={settings.STEEL_API_KEY}&sessionId={session.id}"
            )

            if browser.contexts:
                context = browser.contexts[0]  # for steel browser
            else:
                context = browser.new_context()  # <-- create one if empty

            if context.pages:
                page = context.pages[0]
            else:
                page = context.new_page()

            if detect_if_logged_in(page):
                logger.info("🔓 User is already logged into LinkedIn (via Steel Profile).")

                logger.info("✅ Session validated successfully without login.")
                return True

            # ✅ Fixed: added missing arguments
            login_linkedin(page, email, password, user_id)  # ✅ fixed missing args

            try:
                alerts = page.locator("div[role='alert']")
                count = alerts.count()
                for i in range(count):
                    text = alerts.nth(i).inner_text().strip().lower()
                    if (
                        "wrong email or password" in text
                        or "enter a valid username" in text
                    ):
                        logger.error(" test_linkedin_credentials Error Login unsuccessful. User credentials are incorrect")
                        return False
            except TimeoutError:
                pass
            
            page.wait_for_selector("h3.profile-card-name.text-heading-large", timeout=60000)
            logger.info("test_linkedin_credentials Login successful. User credentials are correct")
            return True
        except TimeoutError as e:
            logger.error(f"test_linkedin_credentials Error when verifying user linkedin credentials, {e}")
            return False
        except Exception as e:
            logger.error(f"test_linkedin_credentials Error when verifying user linkedin credentials, {e}")
            return False
        finally:
            safe_release(session)