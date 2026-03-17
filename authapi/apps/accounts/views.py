from django.shortcuts import redirect
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, get_user_model
from django.http import HttpResponse
from django.utils import timezone
from datetime import timedelta
from rest_framework.authtoken.models import Token
from rest_framework.views import APIView
from rest_framework import status
from urllib.parse import quote, unquote
import requests
import dotenv
import os
import json
import base64
from asgiref.sync import async_to_sync
from rest_framework.pagination import PageNumberPagination
from django.db.models import Case, When, Value, IntegerField
from django.db.models import Sum
from django.utils.timezone import now
import time
from django.db.models import Q
import traceback
from google_auth_oauthlib.flow import Flow
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from rest_framework.response import Response
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from django.conf import settings

from apps.core.llms import openai_chat, deepseek_chat
from authapp.report_service import send_login_error_email
from apps.core.helpers import safe_b64decode, safe_b64encode
from authapp.utils import (
    build_response,
    generate_reference,
    extract_valid_json,
    extract_and_save_resume_info,
    generate_user_preferences,
    automation_pipeline_user,
    get_user_cv_text,
    extract_code_linkedin_message,
    decode_url_encoded_data,
    generate_user_text_rag,
)
from apps.profiles.models import (
    UserFiles,
    UserPreferences,
    LocationFilterChoices,
    UserDetails,
    UserCommonQuestions,
    UserFilesRag,
)
from apps.jobs.models import UserJobs, AdditionalData, JobStatus
from apps.linkedin.models import UserLinkedInAccountCredentials, UserScraperLogs
from apps.subscriptions.models import Plans, UserPlans, PlanNames, DurationChoices
from apps.accounts.models import GoogleAccount
from apps.reports.models import UserReports, ReportingFrequency, ReportType
from apps.adminpanel.models import AdminUser, AdminRole, AdminAuditLog
from apps.adminpanel.permissions import admin_required_class_view, get_client_ip
from authapp.knowledge_center.rag import KnowledgeCenter
from apps.core.logger import setup_logger

# Load environment variables
dotenv.load_dotenv()

logger = setup_logger(__name__)

GOOGLE_SCOPES = settings.GOOGLE_SCOPES


class GoogleSignInView(APIView):
    def post(self, request):
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=GOOGLE_SCOPES,
            redirect_uri=settings.GOOGLE_REDIRECT_URI,
        )

        try:
            auth_url, state = flow.authorization_url(
                access_type="offline",
                include_granted_scopes="true",
                prompt="select_account",
            )

        except Exception as e:
            return build_response(
                message="Failed to generate authorization URL",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        if not auth_url or not state:
            return build_response(
                message="Authorization URL or state not generated",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return build_response(
            message="Google SignIn Process",
            status=True,
            status_code=200,
            response={"auth_url": auth_url},
            http_status_code=status.HTTP_200_OK,
        )

    def get(self, request):
        state = request.GET.get("state")
        code = request.GET.get("code", None)
        if not code:
            return redirect(
                f"https://cleverwayai.com/login?success=false@reason=oauth-callback-missing-code"
            )

        if not state:
            return redirect(
                f"https://cleverwayai.com/login?success=false@reason=oauth-callback-missing-state"
            )

        time.sleep(5)

        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=GOOGLE_SCOPES,
            state=state,
            redirect_uri=settings.GOOGLE_REDIRECT_URI,
        )

        # Exchange the code for tokens
        flow.fetch_token(code=code)

        # The ID token is in flow.credentials.id_token
        max_retries = 3
        retry_delay = 2

        for attempt in range(max_retries):
            try:
                idinfo = id_token.verify_oauth2_token(
                    flow.credentials.id_token,
                    google_requests.Request(),
                    settings.GOOGLE_CLIENT_ID,
                )
                break  # success
            except ValueError as e:
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    return redirect(
                        f"https://cleverwayai.com/login?success=false@reason={str(e)}"
                    )

        # Extract profile info
        email = idinfo["email"]
        first_name = idinfo.get("given_name", "")
        last_name = idinfo.get("family_name", "")

        # Find or create user
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "username": email,
                "first_name": first_name,
                "last_name": last_name,
            },
        )

        token, _ = Token.objects.get_or_create(user=user)
        # Decide redirect based on new or existing user
        redirect_base = "https://cleverwayai.com"

        if created:
            return redirect(f"{redirect_base}/upload-resume?success=true&token={token.key}&new_user=true")
        else:
            return redirect(f"{redirect_base}/dashboard?success=true&token={token.key}&new_user=false")


class GoogleEmailAccessView(APIView):
    """
    Used when a logged-in user wants to connect their Gmail (no session required).
    Stateless: encodes the user ID inside the OAuth state.
    """

    def post(self, request):
        user = request.user
        if not user or not user.is_authenticated:
            return Response({"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

        # Encode user ID safely inside state
        state_payload = {"user_id": user.id}
        encoded_state = base64.urlsafe_b64encode(json.dumps(state_payload).encode()).decode()

        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=settings.GOOGLE_GMAIL_SCOPES,
            redirect_uri=settings.GOOGLE_REDIRECT_URI_EMAIL,
        )

        # Generate authorization URL with encoded state
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
            state=encoded_state,
        )

        return Response({"auth_url": auth_url}, status=status.HTTP_200_OK)

    def get(self, request):
        # Extract OAuth code + encoded state
        state = request.GET.get("state")
        code = request.GET.get("code")

        if not code or not state:
            return Response({"error": "Missing state or code"}, status=status.HTTP_400_BAD_REQUEST)

        # Decode user_id from state (no session)
        try:
            decoded_json = base64.urlsafe_b64decode(state.encode()).decode()
            state_payload = json.loads(decoded_json)
            user_id = state_payload["user_id"]
        except Exception as e:
            return Response({"error": f"Invalid state data: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)

        # Exchange the code for tokens
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=settings.GOOGLE_GMAIL_SCOPES,
            redirect_uri=settings.GOOGLE_REDIRECT_URI_EMAIL,
        )

        flow.fetch_token(code=code)
        creds = flow.credentials

        # Fetch user from DB
        UserModel = get_user_model()
        try:
            user = UserModel.objects.get(id=user_id)
        except UserModel.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        # Save or update Gmail credentials
        GoogleAccount.objects.get_or_create(
            user=user,
            defaults={
                "access_token": creds.token,
                "refresh_token": getattr(creds, "refresh_token", None),
                "token_expiry": creds.expiry if creds.expiry else None,
                "scope": " ".join(settings.GOOGLE_GMAIL_SCOPES),
            },
        )
        logger.info(f"Successfully saved Gmail credentials for user ID: {user_id}")
        # Redirect to dashboard success page
        return redirect(f"{settings.FRONTEND_URL}/dashboard?tab=secure-auto-apply")


class UserSignupView(APIView):
    def post(self, request):
        email = request.data.get("email")
        username = request.data.get("username")
        password = request.data.get("password")
        first_name = request.data.get("first_name")
        last_name = request.data.get("last_name")

        if not email:
            return build_response(
                message="Missing Email",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not username:
            return build_response(
                message="Missing Username",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not password:
            return build_response(
                message="Missing Password",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(email=email).exists():
            return build_response(
                message="Email already in use",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(username=username).exists():
            return build_response(
                message="Username already in use",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.create_user(
                username=username, email=email, password=password
            )
            if user.first_name:
                user.first_name = first_name
            if user.last_name:
                user.last_name = last_name
            user.save()

            token, _ = Token.objects.get_or_create(user=user)

            return build_response(
                message="Signup successful",
                status=True,
                status_code=201,
                response={"token": token.key},
                http_status_code=status.HTTP_201_CREATED,
            )

        except Exception as e:
            return build_response(
                message="Signup failed",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class UserLoginView(APIView):

    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")

        try:
            user = User.objects.filter(email=email).first()
        except User.DoesNotExist:
            return build_response(
                message="Invalid email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        user = authenticate(username=user.username, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return build_response(
                message="Login successful",
                status=True,
                status_code=200,
                response={
                    "token": token.key,
                },
                http_status_code=status.HTTP_200_OK,
            )
        return build_response(
            message="Incorrect password",
            status=False,
            status_code=400,
            http_status_code=status.HTTP_400_BAD_REQUEST,
        )

    def get(self, request):
        email = request.query_params.get("email")
        password = request.query_params.get("password")

        if not email or not password:
            return build_response(
                message="Email and password are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return build_response(
                message="Invalid email or user not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )

        # Authenticate user
        user = authenticate(username=user.username, password=password)
        if not user:
            return build_response(
                message="Incorrect password",
                status=False,
                status_code=401,
                http_status_code=status.HTTP_401_UNAUTHORIZED,
            )

        # Check admin privileges
        if user.is_staff or user.is_superuser:
            token, _ = Token.objects.get_or_create(user=user)
            return build_response(
                message="Login successful",
                status=True,
                status_code=200,
                response={
                    "token": token.key,
                },
                http_status_code=status.HTTP_200_OK,
            )

        return build_response(
            message="Access denied - not an admin",
            status=False,
            status_code=403,
            response={"email": user.email, "is_admin": False},
            http_status_code=status.HTTP_403_FORBIDDEN,
        )


class ChangePasswordView(APIView):
    def post(self, request):

        try:
            user = User.objects.filter(pk=request.user.id).first()
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        old_password = request.data.get("old_password")
        new_password = request.data.get("new_password")

        if not old_password or not new_password:
            return build_response(
                message="Old password and new password are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        if not user.check_password(old_password):
            return build_response(
                message="Old password is not correct",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        user.set_password(new_password)
        user.save()

        return build_response(
            message="Password changed successfully",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK,
        )


class GetUserEmailView(APIView):
    def get(self, request):
        try:
            return build_response(
                message="User email retrieved successfully",
                status=True,
                status_code=200,
                response={"email": request.user.email},
                http_status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            return build_response(
                message="Failed to retrieve user email",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class GmailMessagesView(APIView):

    def get(self, request):

        user_id = request.query_params.get("user_id")
        try:
            if user_id:
                # Admin or system call: fetch by user_id
                try:
                    user = User.objects.get(id=user_id)
                except User.DoesNotExist:
                    logger.error(f"User with id {user_id} does not exist.")
                    return build_response(
                        message="Missing user_id parameter",
                        status=False,
                        status_code=400,
                        http_status_code=status.HTTP_400_BAD_REQUEST
                    )

            try:
                google_account = GoogleAccount.objects.get(user=user)
            except GoogleAccount.DoesNotExist:
                logger.error(f"GoogleAccount for user id {user.id} does not exist.")
                return build_response(
                    message="Gmail account not connected",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND
                )

            # Step 2: Rebuild credentials
            creds_data = {
                "token": google_account.access_token,
                "refresh_token": google_account.refresh_token,
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "scopes": settings.GOOGLE_GMAIL_SCOPES,
            }

            creds = Credentials(**creds_data)

            # Step 3: Refresh token if expired
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
                # update DB
                google_account.access_token = creds.token
                google_account.token_expiry = creds.expiry
                google_account.save(update_fields=["access_token", "token_expiry"])

            # Step 4: Connect to Gmail API
            try:
                service = build("gmail", "v1", credentials=creds)
                results = (
                    service.users()
                    .messages()
                    .list(userId="me", maxResults=5, labelIds=["INBOX"])
                    .execute()
                )

                messages = results.get("messages", [])

                if not messages:
                    logger.info(f"No messages found for user id {user.id}.")
                    return build_response(
                        message="No messages Found",
                        status=False,
                        status_code=200,
                        response={"message": []},
                        http_status_code=status.HTTP_200_OK
                    )

            except Exception as e:
                logger.error(f"Gmail API error for user id {user.id}: {str(e)}")
                return build_response(
                    message=f"Gmail API error: {str(e)}",
                    status=False,
                    status_code=500,
                    http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

            # Step 5: Fetch details for each message
            final_messages = []
            for msg in messages:
                try:
                    message_data = (
                        service.users()
                        .messages()
                        .get(userId="me", id=msg["id"], format="metadata", metadataHeaders=["Subject", "From", "Date"])
                        .execute()
                    )

                    headers = message_data.get("payload", {}).get("headers", [])
                    msg_info = {h["name"]: h["value"] for h in headers}
                    snippet = message_data.get("snippet", "")

                    final_messages.append(
                        {
                            "id": msg["id"],
                            "subject": msg_info.get("Subject", "(No subject)"),
                            "from": msg_info.get("From", "Unknown sender"),
                            "date": msg_info.get("Date", ""),
                            "snippet": snippet,
                        }
                    )
                except Exception:
                    logger.error(f"Failed to fetch message id {msg['id']} for user id {user.id}.")
                    continue

            # Extract the LinkedIn verification code
            linkedin_code_result = extract_code_linkedin_message(final_messages)

            return build_response(
                message="Successfully get the code",
                status=True,
                status_code=200,
                response=linkedin_code_result,
                http_status_code=status.HTTP_200_OK
            )
        except Exception as e:
            logger.error(f"Unexpected error in GmailMessagesView: {str(e)}")
            return build_response(
                message=f"Unexpected error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class GmailStatusView(APIView):

    def get(self, request):
        user = request.user

        try:
            google_account = GoogleAccount.objects.get(user=user)
        except GoogleAccount.DoesNotExist:
            return build_response(
                message="Gmail account not connected",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )

        now = timezone.now()
        token_expiry = google_account.token_expiry

        if token_expiry and token_expiry <= now:
            expired = True
        elif token_expiry and (token_expiry - now).total_seconds() < 300:
            expired = True
        else:
            expired = False

        # Always define creds_data
        creds_data = {
            "token": google_account.access_token,
            "refresh_token": google_account.refresh_token,
            "token_uri": "https://oauth2.googleapis.com/token",
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "scopes": settings.GOOGLE_GMAIL_SCOPES,
        }

        creds = Credentials(**creds_data)

        # Refresh only if expired
        if expired and google_account.refresh_token:
            try:
                creds.refresh(Request())
                google_account.access_token = creds.token
                google_account.token_expiry = creds.expiry
                google_account.save(update_fields=["access_token", "token_expiry"])
                expired = False
            except Exception as e:
                return build_response(
                    message=f"Token refresh failed: {str(e)}",
                    status=False,
                    status_code=500,
                    http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

        # Return status response
        return build_response(
            message="Gmail token status checked",
            status=True,
            status_code=200,
            response={
                "connected": True,
                "expired": expired,
                "expiry_time": google_account.token_expiry.isoformat() if google_account.token_expiry else None
            },
            http_status_code=status.HTTP_200_OK
        )

    def delete(self, request):
        user = request.user
        try:
            google_account = GoogleAccount.objects.get(user=user)
        except GoogleAccount.DoesNotExist:
            return build_response(
                message="No Gmail account found for this user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )

        google_account.delete()
        return build_response(
            message="Gmail access has been successfully disconnected and data deleted",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK
        )


__all__ = [
    "GoogleSignInView",
    "GoogleEmailAccessView",
    "UserSignupView",
    "UserLoginView",
    "ChangePasswordView",
    "GetUserEmailView",
    "GmailMessagesView",
    "GmailStatusView",
]
