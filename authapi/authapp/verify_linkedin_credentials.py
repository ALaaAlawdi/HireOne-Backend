from playwright.sync_api import sync_playwright


def test_linkedin_credentials(email, password):
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=False)
            page = browser.new_page()
            page.goto("https://www.linkedin.com/login", wait_until="load")
            page.wait_for_selector("input#username", timeout=10000)
            page.fill("input#username", email)
            page.fill("input#password", password)
            page.click("button[type='submit']", force=True)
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
                        print("❌ Login unsuccessful. User credentials are incorrect")
                        return False
            except TimeoutError:
                pass

            page.wait_for_selector(
                "h3.profile-card-name.text-heading-large", timeout=300000
            )
            print("✅ Login successful. User credentials are correct")
            return True
        except TimeoutError as e:
            print(f"⚠️ Error when verifying user linkedin credentials, {e}")
            return False
        except Exception as e:
            print(f"⚠️ Error when verifying user linkedin credentials, {e}")
            return False
