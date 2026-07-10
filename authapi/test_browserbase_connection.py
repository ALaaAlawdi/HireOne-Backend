import os
from browserbase import Browserbase
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

load_dotenv()

def test_connection():
    api_key = os.getenv("BROWSERBASE_API_KEY")
    if not api_key:
        print("Error: BROWSERBASE_API_KEY not found in environment.")
        return

    print(f"Connecting to Browserbase with key: {api_key[:10]}...")
    bb = Browserbase(api_key=api_key)
    
    try:
        # Create a session
        print("Creating session...")
        session = bb.sessions.create() # project_id should be resolved automatically from the API key
        print(f"Session created: {session.id}")
        
        # Connect with Playwright
        print("Connecting Playwright over CDP...")
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(session.connect_url)
            context = browser.contexts[0]
            page = context.pages[0]
            
            print("Navigating to LinkedIn...")
            page.goto("https://www.linkedin.com", wait_until="domcontentloaded")
            print(f"Page title: {page.title()}")
            
            browser.close()
        
        print("Test successful!")
    except Exception as e:
        print(f"Test failed: {e}")

if __name__ == "__main__":
    test_connection()
