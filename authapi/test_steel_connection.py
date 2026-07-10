import os
import time
from steel import Steel
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("STEEL_API_KEY")
print(f"Using API Key: {api_key[:10]}...")

client = Steel(steel_api_key=api_key)

try:
    print("Creating session...")
    # Hobby plan compatible settings
    session = client.sessions.create(
        solve_captcha=False,
        persist_profile=True
    )
    print(f"Session created: {session.id}")
    print(f"Websocket URL: {session.websocket_url}")
    
    with sync_playwright() as pw:
        print("Connecting to browser...")
        browser = pw.chromium.connect_over_cdp(session.websocket_url)
        print("Connected!")
        page = browser.new_page()
        print("Navigating to LinkedIn...")
        page.goto("https://www.linkedin.com", wait_until="domcontentloaded")
        print(f"Title: {page.title()}")
        browser.close()
    
    print("Releasing session...")
    client.sessions.release(session.id)
    print("Done!")

except Exception as e:
    print(f"Error: {e}")
    if 'session' in locals():
        client.sessions.release(session.id)
