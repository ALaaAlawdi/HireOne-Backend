import datetime
from django.utils import timezone
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from django.conf import settings 
from .models import GoogleAccount


def get_flow(state: str = None) -> Flow:
    return Flow.from_client_config(
        {
            "web": {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=settings.GOOGLE_GMAIL_SCOPES,
        redirect_uri=settings.GOOGLE_REDIRECT_URI,
        state=state,
    )

def refresh_tokens_if_needed(google_account: GoogleAccount) -> GoogleAccount:
    creds = Credentials(
        token=google_account.access_token,
        refresh_token=google_account.refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=settings.GOOGLE_GMAIL_SCOPES,
    )
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(GoogleRequest())
        google_account.access_token = creds.token
        google_account.token_expiry = creds.expiry
        google_account.save(update_fields=["access_token", "token_expiry"])
    return google_account

def get_gmail_service(google_account: GoogleAccount):
    google_account = refresh_tokens_if_needed(google_account)
    creds = Credentials(
        token=google_account.access_token,
        refresh_token=google_account.refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=settings.GOOGLE_GMAIL_SCOPES,
    )
    
    service = build('gmail', 'v1', credentials=creds)
    return service

def list_gmail_messages(google_account: GoogleAccount, max_results=10):
    service = get_gmail_service(google_account)
    results = service.users().messages().list(userId='me', maxResults=max_results).execute()
    messages = results.get('messages', [])
    return messages

def get_gmail_message_detail(google_account: GoogleAccount, message_id: str):
    service = get_gmail_service(google_account)
    message = service.users().messages().get(userId='me', id=message_id, format='full').execute()
    return message