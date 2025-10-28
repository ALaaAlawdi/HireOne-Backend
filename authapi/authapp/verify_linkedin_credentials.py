from playwright.sync_api import sync_playwright
from .logger import setup_logger
import random

logger = setup_logger(__name__)

def test_linkedin_credentials(email, password):

    logger.info("test_linkedin_credentials Starting Test Linkedin Credentials")

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=False)
            page = browser.new_page()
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
            

            page.wait_for_timeout(timeout=5000)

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

            page.wait_for_selector(
                "h3.profile-card-name.text-heading-large", timeout=300000
            )
            logger.info("test_linkedin_credentials Login successful. User credentials are correct")
            return True
        except TimeoutError as e:
            logger.error(f"test_linkedin_credentials Error when verifying user linkedin credentials, {e}")
            return False
        except Exception as e:
            logger.error(f"test_linkedin_credentials Error when verifying user linkedin credentials, {e}")
            return False
