import json
import os
from steel import Steel
from dotenv import load_dotenv

load_dotenv()



# Initialize Steel client
client = Steel(steel_api_key=os.getenv("STEEL_API_KEY"))

SESSION_FILE = "session_data.json"

def create_and_save_session():
    """
    Create a new browser session with custom settings and save it
    """
    print("=" * 60)
    print("CREATING NEW SESSION")
    print("=" * 60)
    
    # Create session with comprehensive parameters
    session = client.sessions.create(
        # Browser configuration
        block_ads=True,
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        
        # Viewport dimensions
        dimensions={
            "width": 1920,
            "height": 1080
        },
        
        # Proxy configuration
        use_proxy=True,
        
        # Region selection
        region="lax",  # Los Angeles
        
        # Session settings
        namespace="default",
        is_selenium=False,
        solve_captcha=True,
        
        # Stealth configuration
        stealth_config={
            "headless_mode": False,
            "webdriver_mode": False
        },
        
        # Session timeout (in milliseconds)
        api_timeout=300000,  # 5 minutes
        
        # Session context (initial data)
        session_context={
            "cookies": [],
            "local_storage": {},
            "session_storage": {}
        }
    )
    
    print(f"✓ Session created successfully!")
    print(f"  Session ID: {session.id}")
    print(f"  Status: {session.status if hasattr(session, 'status') else 'Active'}")
    
    # Save session data to file
    session_data = {
        "session_id": session.id,
        "created_at": str(session.created_at) if hasattr(session, 'created_at') else "N/A",
        "settings": {
            "block_ads": True,
            "region": "lax",
            "viewport_width": 1920,
            "viewport_height": 1080,
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "solve_captcha": True,
            "api_timeout": 300000
        }
    }
    
    with open(SESSION_FILE, 'w') as f:
        json.dump(session_data, f, indent=4)
    
    print(f"✓ Session data saved to {SESSION_FILE}")
    print(f"\nSession Data:")
    print(json.dumps(session_data, indent=2))
    
    return session


def retrieve_saved_session():
    """
    Retrieve a previously saved session using stored session ID
    """
    print("\n" + "=" * 60)
    print("RETRIEVING SAVED SESSION")
    print("=" * 60)
    
    # Check if session file exists
    if not os.path.exists(SESSION_FILE):
        print("✗ No saved session found!")
        return None
    
    # Load session data from file
    with open(SESSION_FILE, 'r') as f:
        session_data = json.load(f)
    
    session_id = session_data.get("session_id")
    print(f"✓ Found saved session ID: {session_id}")
    print(f"  Created at: {session_data.get('created_at')}")
    print(f"  Settings: {json.dumps(session_data.get('settings'), indent=2)}")
    
    # Retrieve the session from Steel
    try:
        session = client.sessions.retrieve(id=session_id)
        print(f"\n✓ Session retrieved successfully!")
        print(f"  Session ID: {session.id}")
        print(f"  Status: {session.status if hasattr(session, 'status') else 'Active'}")
        return session
    except Exception as e:
        print(f"✗ Error retrieving session: {str(e)}")
        return None


def get_session_context(session_id):
    """
    Get the context data of the session (cookies, storage, etc.)
    """
    print("\n" + "=" * 60)
    print("FETCHING SESSION CONTEXT")
    print("=" * 60)
    
    try:
        context = client.sessions.context(id=session_id)
        print(f"✓ Session context retrieved!")
        print(f"  Context data: {json.dumps(context, indent=2, default=str)}")
        return context
    except Exception as e:
        print(f"✗ Error fetching context: {str(e)}")
        return None


def get_session_live_details(session_id):
    """
    Get the live state of the session (pages, tabs, browser state)
    """
    print("\n" + "=" * 60)
    print("FETCHING SESSION LIVE DETAILS")
    print("=" * 60)
    
    try:
        details = client.sessions.live_details(id=session_id)
        print(f"✓ Live details retrieved!")
        print(f"  Details: {json.dumps(details, indent=2, default=str)}")
        return details
    except Exception as e:
        print(f"✗ Error fetching live details: {str(e)}")
        return None


def release_session(session_id):
    """
    Release/close a session when done
    """
    print("\n" + "=" * 60)
    print("RELEASING SESSION")
    print("=" * 60)
    
    try:
        response = client.sessions.release(id=session_id)
        print(f"✓ Session released successfully!")
        print(f"  Response: {response}")
        return True
    except Exception as e:
        print(f"✗ Error releasing session: {str(e)}")
        return False


def main():
    """
    Main scenario: Create, save, retrieve, and manage a session
    """
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " STEEL BROWSER SESSION SAVE & RETRIEVE SCENARIO ".center(58) + "║")
    print("╚" + "=" * 58 + "╝")
    
    # Step 1: Create and save a new session
    session = create_and_save_session()
    session_id = session.id
    
    # Step 2: Retrieve the saved session
    retrieved_session = retrieve_saved_session()
    
    if retrieved_session:
        # Step 3: Get session context
        get_session_context(session_id)
        
        # Step 4: Get live details
        get_session_live_details(session_id)
        
        # Step 5: Release the session (optional)
        # Uncomment the line below if you want to release the session
        # release_session(session_id)
        
        print("\n" + "=" * 60)
        print("✓ SCENARIO COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print("\nYour session is ready to use and saved for future access!")
    else:
        print("\n✗ Failed to retrieve session")


if __name__ == "__main__":
    main()