import os
from steel import Steel
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("STEEL_API_KEY")
if not api_key:
    print("No STEEL_API_KEY found in .env")
    exit(1)

client = Steel(steel_api_key=api_key)

print("Fetching active sessions...")
try:
    sessions = client.sessions.list()
    if not sessions:
        print("No active sessions found.")
    else:
        for session in sessions:
            if session.status == "live":
                print(f"Releasing session: {session.id}")
                client.sessions.release(session.id)
                print(f"Session {session.id} released.")
            else:
                print(f"Session {session.id} is in status: {session.status}")
except Exception as e:
    print(f"Error: {e}")
