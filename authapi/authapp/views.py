from django.shortcuts import redirect
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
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
from .llms import openai_chat , deepseek_chat
from .report_service import send_login_error_email 
from .helpers import safe_b64decode , safe_b64encode
from rest_framework.pagination import PageNumberPagination
from django.db.models import Case, When, Value, IntegerField
from django.db.models import Sum
from django.utils.timezone import now

from django.core.mail import send_mail
from django.conf import settings as django_settings
from .models import EmailVerification
from .utils import (
    build_response,
    generate_reference,
    extract_valid_json,
    extract_and_save_resume_info,
    generate_user_preferences,
    automation_pipeline_user,
    get_user_cv_text,
    extract_code_linkedin_message,
    build_response,
    generate_reference,
    extract_valid_json,
    automation_pipeline_user,
    generate_user_preferences,
    extract_and_save_resume_info,
    decode_url_encoded_data,
)

from .report_service import prepare_job_report_data , generate_report_html, send_login_error_email, get_user_preferences_form_html
from .crud.steel_profiles import get_or_create_steel_profile , save_profile_id , get_profile_id

from .models import UserFiles, UserPreferences , LocationFilterChoices, PlanNames, DurationChoices , GoogleAccount
import re
from django.conf import settings
from django.core.mail import EmailMessage
from rest_framework.permissions import IsAuthenticated

from .models import (
    UserFiles,
    User,
    UserPreferences,
    UserDetails,
    UserFiles,
    UserJobs,
    AdditionalData,
    JobStatus,
    Plans,
    UserPlans,
    UserCommonQuestions,
    UserFilesRag,
)
from datetime import timedelta, date
from django.core.paginator import Paginator

# Load environment variables
dotenv.load_dotenv()
from rest_framework.response import Response
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated

from .models import (
    UserLinkedInAccountCredentials,
    UserFiles,
    UserPreferences,
    UserDetails,
    UserJobs,
    ReportingFrequency,
    ReportType,
    UserReports,
    UserScraperLogs,
)

# ────────────────────────────────────────────────────────────
# ADMIN & SECURITY IMPORTS
# ────────────────────────────────────────────────────────────
from .admin_permissions import admin_required_class_view, get_client_ip
from .models import AdminUser, AdminRole, AdminAuditLog
from copy import copy

import threading
from .verify_linkedin_credentials import test_linkedin_credentials
from google_auth_oauthlib.flow import Flow
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
import time
from .prompts import getAIPredictionPrompt, getPromptAnswerFromCV
from django.db.models import Q
import json, traceback
from django.contrib.auth import get_user_model
from datetime import  timedelta
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request   # ✅ FIXED
from googleapiclient.discovery import build
from .utils import generate_user_text_rag

# import RAG
from .knowledge_center.rag import KnowledgeCenter


from .logger import setup_logger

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
            # return build_response(
            #     message="Missing OAuth code.",
            #     status=False,
            #     status_code=400,
            #     http_status_code=status.HTTP_400_BAD_REQUEST,
            # )
            return redirect(
                f"https://cleverwayai.com/login?success=false@reason=oauth-callback-missing-code"
            )

        if not state:
            # return build_response(
            #     message="Missing OAuth state.",
            #     status=False,
            #     status_code=400,
            #     http_status_code=status.HTTP_400_BAD_REQUEST,
            # )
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
            redirect_uri=settings.GOOGLE_REDIRECT_URI_EMAIL,  # e.g. http://localhost:8000/api/google/email/callback/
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
        User = get_user_model()
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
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
            if first_name:
                user.first_name = first_name
            if last_name:
                user.last_name = last_name
            user.is_active = False
            user.save()

            verification = EmailVerification.objects.create(user=user)

            verify_url = f"{django_settings.FRONTEND_URL}/verify-email?token={verification.token}"
            send_mail(
                subject="Verify your email - HireOne",
                message=f"Hi {user.username},\n\nPlease verify your email by clicking this link:\n{verify_url}\n\nThis link expires in 24 hours.\n\nThanks,\nHireOne Team",
                from_email=django_settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                html_message=f"""
                <h2>Welcome to HireOne!</h2>
                <p>Hi {user.username},</p>
                <p>Please verify your email by clicking the button below:</p>
                <p><a href="{verify_url}" style="background-color:#4CAF50;color:white;padding:12px 24px;text-decoration:none;border-radius:4px;display:inline-block;">Verify Email</a></p>
                <p>Or copy this link: {verify_url}</p>
                <p>This link expires in 24 hours.</p>
                <br><p>Thanks,<br>HireOne Team</p>
                """,
            )

            return build_response(
                message="Signup successful. Please check your email to verify your account.",
                status=True,
                status_code=201,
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


class VerifyEmailView(APIView):
    def get(self, request):
        token = request.query_params.get("token")
        if not token:
            return build_response(
                message="Missing verification token",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            verification = EmailVerification.objects.get(token=token)
        except EmailVerification.DoesNotExist:
            return build_response(
                message="Invalid verification token",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        if verification.is_expired:
            return build_response(
                message="Verification link has expired. Please request a new one.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = verification.user
        user.is_active = True
        user.save()

        auth_token, _ = Token.objects.get_or_create(user=user)

        verification.delete()

        return build_response(
            message="Email verified successfully",
            status=True,
            status_code=200,
            response={"token": auth_token.key},
            http_status_code=status.HTTP_200_OK,
        )


class ResendVerificationView(APIView):
    def post(self, request):
        email = request.data.get("email")
        if not email:
            return build_response(
                message="Missing email",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.filter(email=email, is_active=False).first()
        if not user:
            return build_response(
                message="No pending verification for this email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        EmailVerification.objects.filter(user=user).delete()
        verification = EmailVerification.objects.create(user=user)

        verify_url = f"{django_settings.FRONTEND_URL}/verify-email?token={verification.token}"
        send_mail(
            subject="Verify your email - HireOne",
            message=f"Hi {user.username},\n\nPlease verify your email by clicking this link:\n{verify_url}\n\nThis link expires in 24 hours.\n\nThanks,\nHireOne Team",
            from_email=django_settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            html_message=f"""
            <h2>Welcome to HireOne!</h2>
            <p>Hi {user.username},</p>
            <p>Please verify your email by clicking the button below:</p>
            <p><a href="{verify_url}" style="background-color:#4CAF50;color:white;padding:12px 24px;text-decoration:none;border-radius:4px;display:inline-block;">Verify Email</a></p>
            <p>Or copy this link: {verify_url}</p>
            <p>This link expires in 24 hours.</p>
            <br><p>Thanks,<br>HireOne Team</p>
            """,
        )

        return build_response(
            message="Verification email resent. Please check your inbox.",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK,
        )


class UserLoginView(APIView):
    
    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")

        user = User.objects.filter(email=email).first()
        if not user:
            return build_response(
                message="Invalid email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        if not user.is_active:
            return build_response(
                message="Please verify your email before logging in.",
                status=False,
                status_code=403,
                http_status_code=status.HTTP_403_FORBIDDEN,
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
    
    def get(self , request):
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
        
        # 🔐 Authenticate user
        user = authenticate(username=user.username, password=password)
        if not user:
            return build_response(
                message="Incorrect password",
                status=False,
                status_code=401,
                http_status_code=status.HTTP_401_UNAUTHORIZED,
            )
        

        # 🧠 Check admin privileges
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


class UserLinkedInAccountView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data

        if not data.get("linkedin_email"):
            return build_response(
                message="email is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("linkedin_password"):
            return build_response(
                message="password is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            if test_linkedin_credentials(data["linkedin_email"], data["linkedin_password"], request.user.id ):
                account, _ = UserLinkedInAccountCredentials.objects.get_or_create(
                    user_id=request.user
                )
                account.linkedin_email = safe_b64encode(unquote(data["linkedin_email"]))
                account.linkedin_password = safe_b64encode(
                    unquote(data["linkedin_password"])
                )
                account.is_authorized = True
                account.save()

                return build_response(
                    message="LinkedIn credentials saved successfully",
                    status=True,
                    status_code=201,
                    http_status_code=status.HTTP_201_CREATED,
                )
            else:
                return build_response(
                    message="LinkedIn credentials incorrect or LinkedIn error",
                    status=False,
                    status_code=500,
                    http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        except Exception as e:
            return build_response(
                message="Failed to save credentials",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def get(self, request):

        try:
            account = UserLinkedInAccountCredentials.objects.filter(user_id=request.user).first()
        except UserLinkedInAccountCredentials.DoesNotExist:
            return build_response(
                message="No LinkedIn credentials found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            ) 
        
        if not account:
            return build_response(
                message="No LinkedIn credentials found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        data = {
            "linkedin_email": safe_b64decode(account.linkedin_email),
            "linkedin_password": safe_b64decode(account.linkedin_password),
            "is_authorized": account.is_authorized,
        }

        return build_response(
            message="Credentials retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )
    
    def put(self, request):
        """
        Disconnect LinkedIn account: clears stored credentials and marks as unauthorized.
        """
        try:
            account = UserLinkedInAccountCredentials.objects.get(user_id=request.user)
        except UserLinkedInAccountCredentials.DoesNotExist:
            return build_response(
                message="No LinkedIn account found to disconnect",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        account.linkedin_email = ""
        account.linkedin_password = ""
        account.is_authorized = False
        account.save()

        return build_response(
            message="Disconnected from LinkedIn successfully",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK,
        )

class ScraperViewToGetLinkedInAccountCredentials(APIView):
    def get(self, request):

        user_id = request.query_params.get("user_id")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        try:
            account = UserLinkedInAccountCredentials.objects.get(user_id=user)
        except UserLinkedInAccountCredentials.DoesNotExist:
            return build_response(
                message=f"No LinkedIn credentials found ",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        data = {
            "linkedin_email": base64.b64decode(account.linkedin_email).decode(),
            "linkedin_password": base64.b64decode(account.linkedin_password).decode(),
        }

        return build_response(
            message="Credentials retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


class ScraperViewToGetLinkedInAccountCredentials(APIView):
    def get(self, request):
        user_id = request.query_params.get("user_id")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        try:
             account = UserLinkedInAccountCredentials.objects.get(user_id=user)
        except UserLinkedInAccountCredentials.DoesNotExist:
            return build_response(
                message="No LinkedIn credentials found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        data = {
            "linkedin_email": base64.b64decode(account.linkedin_email),
            "linkedin_password": base64.b64decode(account.linkedin_password),
        }

        return build_response(
            message="Credentials retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


# Upload Resume
class UserResumeView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return build_response(
                message="No file provided",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        reference = generate_reference(request.user.id, uploaded_file)
        if not reference:
            return build_response(
                message="Failed to generate reference",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        try:
            existing_cv = UserFiles.objects.filter(user_id=request.user).first()
            
            if existing_cv:
                # Delete old file from disk

                old_path = existing_cv.resumePath

                if os.path.exists(old_path):
                    os.remove(old_path)

                # Overwrite existing file
                existing_cv.resumePath = reference
                existing_cv.resumeName = (
                    uploaded_file.name if uploaded_file.name else request.user.name
                )
                
                existing_cv.save()
            else:
                # No existing CV, create new
                UserFiles.objects.create(
                    user_id=request.user,
                    resumePath=reference,
                    resumeName=(
                        uploaded_file.name if uploaded_file.name else request.user.name
                    ),
                )
            threading.Thread(
                target=automation_pipeline_user, args=(request.user,)
            ).start()

        except Exception as e:
            return build_response(
                message="Failed to save or overwrite CV",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return build_response(
            message="CV uploaded successfully",
            status=True,
            status_code=201,
            response={"reference": reference},
            http_status_code=status.HTTP_201_CREATED,
        )

    def get(self, request):
        try:
           cv = UserFiles.objects.filter(user_id=request.user).first()
        except UserFiles.DoesNotExist:
            return build_response(
                message="No resume found for this user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        if cv is None:
            return build_response(
                message="No resume found for this user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        return build_response(
            message="Resume retrieved successfully",
            status=True,
            status_code=200,
            response={"resume_name": cv.resumeName, "resume_reference": cv.resumePath},
            http_status_code=status.HTTP_200_OK,
        )
    
    def delete(self, request):
        try:
            cv = UserFiles.objects.filter(user_id=request.user).first()
            if not cv:
                return build_response(
                    message="No resume found to delete",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Delete file from disk
            # root dir
            file_path = cv.resumePath
            full_path = os.path.join(settings.BASE_DIR, file_path)
            if os.path.exists(full_path):
                os.remove(full_path)

            # Delete database record
            cv.delete()

            return build_response(
                message="Resume deleted successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            return build_response(
                message="Failed to delete resume",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ScraperViewToGetUserResume(APIView):
    def get(self, request):
        user_id = request.query_params.get("user_id")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        try:
            cv = UserFiles.objects.filter(user_id=user).first()
        except UserFiles.DoesNotExist:
            return build_response(
                message="No resume found for this user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        return build_response(
            message="Resume retrieved successfully",
            status=True,
            status_code=200,
            response={"resume_name": cv.resumeName, "resume_reference": cv.resumePath},
            http_status_code=status.HTTP_200_OK,
        )


class ExtractAndSaveResumeView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        stat, mes = extract_and_save_resume_info(request.user)
        if stat:
            return build_response(
                message=mes,
                status=stat,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )
        else:
            return build_response(
                message=f"Failed to extract or parse resume info: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class GenerateUserPreferencesView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):

        success, msg = generate_user_preferences(request.user)

        if success:
            return build_response(
                message="User preferences generated and saved successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )
        else:
            return build_response(
                message=msg,
                status=success,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class UserPreferencesView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data
        user = request.user
        
        # Required Field Validation
        if not data.get("job_locations"):
            return build_response(
                message="Job locations is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("job_titles"):
            return build_response(
                message="Job titles is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        
        job_titles = data.get("job_titles")
        if isinstance(job_titles, list) and len(job_titles) > 20:
            return build_response(
                message="You can only add up to 20 job titles.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            UserPreferences.objects.update_or_create(
                user_id=request.user,
                defaults={
                    "job_locations": data.get("job_locations"),
                    "job_titles": data.get("job_titles"),
                    "location_filter": data.get("location_filter"),

                },
            )

            try:
                logger.info(f"Signal (UserDetails updated) triggered for user ID: {user.id}")
                generate_user_text_rag(user.id)
                
            except Exception as e:
                logger.error(f"[RAG] Error for user {user.id}: {str(e)}")
                return build_response(
                    message="Failed to generate RAG after updating user details",
                    status=False,
                    status_code=500,
                    http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            return build_response(
                    message="Preferences successfully saved",
                    status=True,
                    status_code=201,
                    http_status_code=status.HTTP_201_CREATED,
                )

        except Exception as e:
            return build_response(
                message="Failed to save preferences",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def get(self, request):
        try:
            preferences = UserPreferences.objects.get(user_id=request.user)
        except UserPreferences.DoesNotExist:
            return build_response(
                message="Preferences not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        data = {
            "job_locations": preferences.job_locations,
            "job_titles": preferences.job_titles,
            "location_filter": preferences.location_filter,
           
        }

        return build_response(
            message="Preferences retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )

class RenderUserPreferencesForm(APIView):
    def get(self, request):
        html = get_user_preferences_form_html()
        return HttpResponse(html)


class UpdateUserPrefrencesView(APIView):

    def put(self, request):
        data = request.data
        email = unquote(data.get("email"))

        if not email:
            return build_response(
                message="Email is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return build_response(
                message="No user found with the given email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            preferences = UserPreferences.objects.get_or_create(user_id=user)
        except UserPreferences.DoesNotExist:
            return build_response(
                message="User preferences not found. Please complete preferences first.",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        # Only proceed if AI prediction is disabled

        # Required Field Validation
        if not data.get("first_name"):
            return build_response(
                message="First name is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("last_name"):
            return build_response(
                message="Last name is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("position"):
            return build_response(
                message="Position is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("location"):
            return build_response(
                message="location is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("country_code"):
            return build_response(
                message="Country code is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("mobile_number"):
            return build_response(
                message="Mobile number is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("nationality"):
            return build_response(
                message="Nationality is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("english_proficiency"):
            return build_response(
                message="English proficiency is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("headline"):
            return build_response(
                message="Headline is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("summary"):
            return build_response(
                message="Summary is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("cover_letter"):
            return build_response(
                message="Cover letter is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("user_skills"):
            return build_response(
                message="User skills is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        decode_fields = [
            "first_name",
            "last_name",
            "position",
            "location",
            "country_code",
            "mobile_number",
            "nationality",
            "english_proficiency",
            "arabic_proficiency",
            "headline",
            "summary",
            "cover_letter",
        ]
        for field in decode_fields:
            if data.get(field):
                data[field] = unquote(data[field])

        # user skills decode handling
        user_skills_raw = data.get("user_skills", "")
        if isinstance(user_skills_raw, str):
            # If it's a single string, split on comma and unquote each
            user_skills = [
                unquote(skill).strip()
                for skill in user_skills_raw.split(",")
                if skill.strip()
            ]
        elif isinstance(user_skills_raw, list):
            # If it's already a list, just unquote each
            user_skills = [
                unquote(skill).strip() for skill in user_skills_raw if skill.strip()
            ]
        else:
            user_skills = []

        # Update UserDetails record
        details, _ = UserDetails.objects.get_or_create(user_id=user)
        details.first_name = safe_b64encode(data.get("first_name"))
        details.last_name = safe_b64encode(data.get("last_name"))
        details.position = safe_b64encode(data.get("position"))
        details.location = safe_b64decode(data.get("location"))
        details.country_code = safe_b64encode(data.get("country_code"))
        details.mobile_number = safe_b64encode(data.get("mobile_number"))
        details.nationality = safe_b64encode(data.get("nationality"))
        details.english_proficiency = safe_b64encode(data.get("english_proficiency"))
        details.arabic_proficiency = safe_b64encode(data.get("arabic_proficiency"))
        details.user_skills = safe_b64encode(json.dumps(user_skills))
        details.save()

        # Update relevant preferences
        preferences.headline = data.get("headline")
        preferences.summary = data.get("summary")
        preferences.cover_letter = data.get("cover_letter")
        preferences.save()

        return build_response(
            message="User form data saved successfully",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK,
        )

    def get(self, request):
        email = unquote(request.query_params.get("email"))

        if not email:
            return build_response(
                message="Email is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return build_response(
                message="No user found with the given email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        try:
            details = UserDetails.objects.get(user_id=user)
            preferences = UserPreferences.objects.get(user_id=user)
        except Exception as e:
            return build_response(
                message="Form data not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        data = {
            "first_name": safe_b64decode(details.first_name),
            "last_name": safe_b64decode(details.last_name),
            "position": safe_b64decode(details.position),
            "location": safe_b64decode(details.location),
            "country_code": safe_b64decode(details.country_code),
            "mobile_number": safe_b64decode(details.mobile_number),
            "nationality": safe_b64decode(details.nationality),
            "english_proficiency": safe_b64decode(details.english_proficiency),
            "arabic_proficiency": safe_b64decode(details.arabic_proficiency),
            "user_skills": json.loads(safe_b64decode(details.user_skills)),
            "headline": preferences.headline,
            "summary": preferences.summary,
            "cover_letter": preferences.cover_letter,
        }

        return build_response(
            message="User form retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


class UpdateUserPrefrencesFromWebView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = copy(request.data)

        try:
            user = User.objects.get(pk=request.user.pk)
        except User.DoesNotExist:
            return build_response(
                message="No user found with the given email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        job_locations = data.get("job_locations", None)
        job_titles = data.get("job_titles", None)
        location_filter = request.data.get("location_filter", "all")
        # headlines = data.get("headline", None)
        # summary = data.get("summary", None)
        # cover_letter = data.get("cover_letter", None)
       

        if not job_locations:
            return build_response(
                message="Job locations is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not job_titles:
            return build_response(
                message="Job titles is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        
        if len(job_titles) > 20:
            return build_response(
                message="You can only add up to 20 job titles.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        if len(job_locations) > 20:
            return build_response(
                message="You can only add up to 20 job locations.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            preferences = UserPreferences.objects.get(user_id=user)
            preferences.job_locations = job_locations
            preferences.job_titles = job_titles
            preferences.location_filter = location_filter

            preferences.save()

           
            
        except UserPreferences.DoesNotExist:
            preferences = UserPreferences.objects.create(
                user_id=user,
                job_locations=job_locations,
                job_titles=job_titles,
                location_filter=location_filter
            )
        
        preferences.save()

        return build_response(
            message="User Preferences Updated successfully",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK,
        )

    def get(self, request):

        try:
            user = User.objects.get(pk=request.user.pk)
        except User.DoesNotExist:
            return build_response(
                message="No user found with the given email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
            
        preferences = UserPreferences.objects.filter(user_id=user).first()
        
        if not preferences:
            return build_response(
                message="User Preferences not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        
        data = {
            "job_locations": preferences.job_locations,
            "job_titles": preferences.job_titles,
            "location_filter": preferences.location_filter,
            # "headline": preferences.headline,
            # "summary": preferences.summary,
            # "cover_letter": preferences.cover_letter, 
        }
        
        return build_response(
            message="User Preferences retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


class UpdateUserDetailsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data

        try:
            user = User.objects.get(pk=request.user.pk)
        except User.DoesNotExist:
            return build_response(
                message="No user found with the given email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        details, _ = UserDetails.objects.get_or_create(user_id=user)

        if data.get("first_name"):
            first_name = decode_url_encoded_data(data.get("first_name"))
            details.first_name = safe_b64encode(first_name) if first_name else None

        if data.get("last_name"):
            last_name = decode_url_encoded_data(data.get("last_name"))
            details.last_name = safe_b64encode(last_name) if last_name else None
        if data.get("position"):
            position = (
                decode_url_encoded_data(data.get("position"))
                if isinstance(data.get("position"), str)
                else None
            )
            details.position = safe_b64encode(position) if position else None

        if data.get("location"):
            location = (
                decode_url_encoded_data(data.get("location"))
                if isinstance(data.get("location"), str)
                else None
            )

            details.location = safe_b64encode(location) if location else None
        if data.get("country_code"):
            country_code = decode_url_encoded_data(data.get("country_code"))
            details.country_code = (
                safe_b64encode(country_code) if country_code else None
            )
        if data.get("mobile_number"):
            mobile_number = decode_url_encoded_data(data.get("mobile_number"))
            details.mobile_number = (
                safe_b64encode(mobile_number) if mobile_number else None
            )

        if data.get("nationality"):
            nationality = decode_url_encoded_data(data.get("nationality"))
            details.nationality = safe_b64encode(nationality) if nationality else None
        if data.get("english_proficiency"):
            english_proficiency = decode_url_encoded_data(
                data.get("english_proficiency")
            )
            details.english_proficiency = (
                safe_b64encode(english_proficiency) if english_proficiency else None
            )

        if data.get("arabic_proficiency"):
            arabic_proficiency = decode_url_encoded_data(data.get("arabic_proficiency"))
            details.arabic_proficiency = (
                safe_b64encode(arabic_proficiency) if arabic_proficiency else None
            )
        if data.get("user_skills"):
            skills = data.get("user_skills", "")
            if isinstance(skills, str):
                raw_skills = decode_url_encoded_data(data.get("user_skills", ""))
                user_skills = [
                    skill.strip() for skill in raw_skills.split(",") if skill.strip()
                ]
            elif isinstance(skills, list):
                user_skills = [
                    decode_url_encoded_data(skill) for skill in skills if skill.strip()
                ]
            else:
                user_skills = []
            details.user_skills = safe_b64encode(json.dumps(user_skills))
        details.save()

        try:
                logger.info(f"(UserDetails updated) triggered for user ID: {user.id}")
                generate_user_text_rag(user.id)

        except Exception as e:
            logger.error(f"[RAG] Error for user {user.id}: {str(e)}")
            return build_response(
                message="Failed to generate RAG after updating user details",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
        return build_response(
            message="User Details Updated successfully",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK,
        )

    def get(self, request):

        try:
            user = User.objects.get(pk=request.user.pk)
        except User.DoesNotExist:
            return build_response(
                message="No user found with the given email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            details = UserDetails.objects.get(user_id=user)
        except UserDetails.DoesNotExist:
            return build_response(
                message="User Details data not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        data = {
            "first_name": safe_b64decode(details.first_name),
            "last_name": safe_b64decode(details.last_name),
            "position": safe_b64decode(details.position),
            "location": safe_b64decode(details.location),
            "country_code": safe_b64decode(details.country_code),
            "mobile_number":safe_b64decode(safe_b64decode(details.mobile_number)),
            "nationality": safe_b64decode(details.nationality),
            "english_proficiency": safe_b64decode(details.english_proficiency),
            "arabic_proficiency": safe_b64decode(details.arabic_proficiency),
            "user_skills": (
                json.loads(safe_b64decode(details.user_skills))
                if isinstance(details.user_skills, str)
                else details.user_skills
            ),
        }   

        return build_response(
            message="User form retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


class ChatbotAPIView(APIView):

    def post(self, request):

        question = request.data.get("question")
        user_id = request.data.get("user_id")
    
        if not question or not user_id:
            return build_response(
                message="Question is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        
        try:
            common_questions , created = UserCommonQuestions.objects.get_or_create(user_id=user_id)
        except UserCommonQuestions.DoesNotExist:
                return build_response(
                    message="Question is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
        
        
        # retrieve the rag 
        userRagfiles = UserFilesRag.objects.filter(user_id=user_id).last()

        if not userRagfiles:
            try:
                logger.info(f"Generate RAG for User: {user_id}")
                s , message = generate_user_text_rag(user_id)
                if s: 
                    userRagfiles = UserFilesRag.objects.filter(user_id=user_id).last()
            except Exception as e:
                logger.error(f"[RAG] Error for user {user_id}: {str(e)}")
                pass
        else:
            logger.info(f"[RAG] RAG already exists for user {user_id}, skipping regeneration.")


        
        kc = KnowledgeCenter(collection_name=str(userRagfiles.file_name))

        docs_rag = async_to_sync(kc.get_answer)(
            query=question,
            similarity_ratio=5,
            file_path=userRagfiles.file_path,
            
        )
        print(f"RAG DOCS: {docs_rag}")
        rag_text = "\n\n".join([doc["text"] for doc in docs_rag])
        print(f"RAG TEXT: {rag_text}")
        print(f"file name : {userRagfiles.file_name} file path: {userRagfiles.file_path}")


        ai_prediction = getattr(common_questions, "answer_mode", None)

        # here we need to add the smei mode or ai mode
        # from the question model

        if not ai_prediction:
            ai_prediction = "ai"

        common_q = getPromptAnswerFromCV(common_questions=common_questions)

        
        user_cv_text = None
        if ai_prediction == "ai":
            user_cv_text = getAIPredictionPrompt()
        else:
            user_cv_text = common_q 
        # Get user CV/profile text
        
        if not user_cv_text:
            return build_response(
                message="User CV not found or empty",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        # Build the prompt
        prompt = (
            f"{user_cv_text}\n\n"
            "Remember answer the Quetion based on the User CV's\n"
            f"\n\nQuestion: {question}\n"
            f"\n\nContext : {rag_text}\n"
            "Answer in JSON format with the key 'answer'.\n"
            'Output as:  {"answer": { "string" }}'
        )
        
        # Get answer from OpenAI
        try:
            MAX_RETRIES = 3
            RETRY_DELAY = 3  # seconds

            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    answer = openai_chat(prompt)
                    # validate the answer format
                    answer = extract_valid_json(answer)

                    return build_response(
                        message="Chatbot response generated successfully",
                        status=True,
                        status_code=200,
                        response={"answer": answer},
                        http_status_code=status.HTTP_200_OK,
                    )

                except Exception as es:
                    if attempt < MAX_RETRIES:
                        # logger.warning(f"Attempt {attempt} failed: {e}. Retrying...")
                        time.sleep(RETRY_DELAY)
                    else:
                        return build_response(
                                message=f"Failed to generate chatbot response after retries: {str(es)}",
                                status=False,
                                status_code=500,
                                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            )
                                    
        except Exception as e:
            return build_response(
                message=f"Failed to generate chatbot response after retries: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )



class UserJobsView(APIView):

    def post(self, request):
        if not isinstance(request.data, list):
            return build_response(
                message="Expected a list of job entries",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(id=request.data[0].get("user_id"))
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        saved_jobs = []

        for item in request.data:
            title = item.get("job_title", "<unknown job>")

            # Required field validation
            if not item.get("job_title"):
                return build_response(
                    message=f"job_title is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("company_name"):
                return build_response(
                    message=f"company_name is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("company_url"):
                return build_response(
                    message=f"company_url is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("location"):
                return build_response(
                    message=f"location is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("job_url"):
                return build_response(
                    message=f"job_url is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("work_type"):
                return build_response(
                    message=f"work_type is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("posted_at"):
                return build_response(
                    message=f"posted_at is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("salary"):
                return build_response(
                    message=f"salary is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("description"):
                return build_response(
                    message=f"description is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("is_easy_apply"):
                return build_response(
                    message=f"is easy apply status is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not item.get("user_id"):
                return build_response(
                    message=f"user_id is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            
            if not item.get("apply_url"):
                return build_response(
                    message=f"apply_url is required (item {title})",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                job = UserJobs.objects.create(
                    user_id=user,
                    job_title=item.get("job_title"),
                    company_name=item.get("company_name"),
                    company_url=item.get("company_url"),
                    location=item.get("location"),
                    job_url=item.get("job_url"),
                    work_type=item.get("work_type"),
                    posted_at=item.get("posted_at"),
                    salary=item.get("salary"),
                    apply_url = item.get("apply_url"),
                    description=item.get(
                        "description"
                    ),  # always pending regardless of input
                    is_easy_apply=item.get("is_easy_apply"),
                )
                if not job.is_easy_apply:
                    job.status = JobStatus.DIRECT_APPLY
                else:
                    job.status = JobStatus.IN_PROGRESS
                job.save()
                saved_jobs.append({"id": job.id, "job_title": job.job_title})
            except Exception as e:
                return build_response(
                    message="Failed to save one or more jobs",
                    status=False,
                    status_code=500,
                    response={"error": str(e)},
                    http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return build_response(
            message="Jobs saved successfully",
            status=True,
            status_code=201,
            response={"jobs": saved_jobs},
            http_status_code=status.HTTP_201_CREATED,
        )

    def get(self, request):

        try:
            user = User.objects.get(id=request.GET.get("user_id"))
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        try:
            jobs_qs = UserJobs.objects.filter(user_id=user).order_by("-id")
            user_prefs = UserPreferences.objects.filter(user_id_id=user.id).first()
                
            if user_prefs and user_prefs.job_locations:
                    locations = user_prefs.job_locations
                    if isinstance(locations, str):
                        try:
                            locations = json.loads(locations)
                        except Exception:
                            locations = [locations]
                    

                    q_obj = Q()
                    for loc in locations:
                        if isinstance(loc, str) and loc.strip():
                            q_obj |= Q(location__icontains=loc)


                    if q_obj.children:
                        jobs_qs = jobs_qs.filter(q_obj)
                    else:
                        jobs_qs = jobs_qs.none()

        except UserJobs.DoesNotExist:
            return build_response(
                message="List of jobs not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        
        job_list = []
        for job in jobs_qs:
            job_list.append(
                {
                    "id": job.id,
                    "job_title": job.job_title,
                    "company_name": job.company_name,
                    "company_url": job.company_url,
                    "location": job.location,
                    "job_url": job.job_url,
                    "apply_url": job.apply_url,
                    "work_type": job.work_type,
                    "posted_at": job.posted_at,
                    "salary": job.salary,
                    "description": job.description,
                    "status": job.status,
                    "created_at": job.created_at,
                    "updated_at": job.updated_at,
                    "is_easy_apply": job.is_easy_apply,
                }
            )

        return build_response(
            message="Jobs retrieved successfully",
            status=True,
            status_code=200,
            response={"jobs": job_list},
            http_status_code=status.HTTP_200_OK,
        )

    def put(self, request):

        data = request.data
        job_id = data.get("job_id")
        new_status = data.get("status")
        user_id = data.get("user_id")
    

        if not user_id:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        if job_id is None or new_status is None:
            return build_response(
                message="Both 'job_id' and 'status' are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        
        try:
            job = UserJobs.objects.get(id=job_id, user_id=user_id)
        except UserJobs.DoesNotExist:
            return build_response(
                message="Job not found for the current user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        job.status = new_status
        job.updated_at = timezone.now()
        job.save()

        return build_response(
            message="Job status updated successfully",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK,
        )

class GetUSerJobsForWebView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_id = request.user.id
        is_easy_apply_param = request.GET.get("is_easy_apply")
        page = int(request.GET.get("page", 1))          # default 1
        page_size = int(request.GET.get("page_size", 5))  # default 10

        if is_easy_apply_param is None:
            return build_response(
                message="is_easy_apply parameter is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        if is_easy_apply_param.lower() == "true":
            is_easy_apply = True
        elif is_easy_apply_param.lower() == "false":
            is_easy_apply = False
        else:
            is_easy_apply = None

        jobs = UserJobs.objects.filter(
            user_id=user_id, is_easy_apply=is_easy_apply
        ).order_by("-id")

        paginator = Paginator(jobs, page_size)
        current_page = paginator.get_page(page)

        job_list = []
        for job in current_page.object_list:
            print(f"showing job date {job.created_at} with easy apply {job.is_easy_apply}")
            job_list.append(
                {
                    "id": job.id,
                    "job_title": job.job_title,
                    "company_name": job.company_name,
                    "company_url": job.company_url,
                    "location": job.location,
                    "job_url": job.job_url,
                    "apply_url": job.apply_url,
                    "work_type": job.work_type,
                    "posted_at": job.posted_at,
                    "salary": job.salary,
                    "description": job.description,
                    "status": job.status,
                    "created_at": job.created_at,
                    "is_easy_apply": job.is_easy_apply,
                }
            )


        return build_response(
            message="Jobs retrieved successfully",
            status=True,
            status_code=200,
            response={
                "jobs": job_list,
                "page": page,
                "page_size": page_size,
                "total_pages": paginator.num_pages,
                "total_jobs": paginator.count,
                "has_next": current_page.has_next(),
                "has_previous": current_page.has_previous(),
            },
            http_status_code=status.HTTP_200_OK,
        )

class RunScraperView(APIView):

    def runScraper(self, flask_url, payload, attempts, log_entry, user: User):
        error_logs = []
        email_sent = True

        for i in range(attempts):
            try:
                error_flag = 0
                logger.info(f"👤 Starting job for user Attempt #{i+1}...")
                response = requests.post(flask_url, json=payload)

                data = response.json()
                if response.status_code == 200 and data and "results" in data:
                    for job in data["results"]:
                        if "error" in job:
                            error_logs.append(
                                {
                                    f"error_at_attempt_{i+1}": job["error"],
                                    "job_title": job.get("job_title"),
                                }
                            )
                            error_flag += 1

                            if job["error"] and "not available" in job["error"]:

                                match = re.search(
                                    r"API error for '(.+?)':", job["error"]
                                )
                                label = match.group(1) if match else "unknown_label"

                                AdditionalData.objects.create(
                                    user_id=user,
                                    job=UserJobs.objects.get(id=job["job_id"]),
                                    data_and_label={label: None},
                                )

                    if error_flag == 0:
                        log_entry.scraper_logs = error_logs
                        log_entry.updated_at = timezone.now()
                        log_entry.number_of_retries = attempts
                        log_entry.save()
                        logger.info(f"✅ Finished job with no errors")
                        return 200

                elif data:
                    status = data["status"]
                    error = data["error"]
                    is_system_failure = data["is_system_failure"]
                    error_logs.append(
                        {
                            f"error_at_attempt_{i+1}": error,
                            "status": status,
                            "is_system_failure": is_system_failure,
                        }
                    )

                    if not email_sent and is_system_failure is False:
                        # send_login_error_email(user.email, error)
                        email_sent = True

            except requests.exceptions.RequestException as e:
                error_logs.append(
                    {
                        f"error_at_attempt_{i+1}": "could not establish connection to scraper",
                        "status": "failed",
                        "is_system_failure": True,
                    }
                )
                log_entry.updated_at = timezone.now()
                log_entry.number_of_retries = i + 1
                log_entry.save()

        log_entry.scraper_logs = error_logs
        log_entry.updated_at = timezone.now()
        log_entry.number_of_retries = i + 1
        log_entry.save()

        return 500

    def post(self, request):

        flask_url = os.getenv("EASY_APPLY_FLASK_URL")

        if not flask_url:
            return build_response(
                message="Flask Url not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        attempts = 1

        user_id = request.data.get("user_id")
        payload = {"user_id": user_id}

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        # Check for UserDetails existence
        if not UserDetails.objects.filter(user_id=user).exists():
            return build_response(
                message="UserDetails not found. Please complete your details.",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        # Check for LinkedIn credentials
        linkedin_account = getattr(user, "userlinkedinaccountcredentials", None)
        if not linkedin_account or not linkedin_account.is_authorized:
            return build_response(
                message="Invalid LinkedIn Credentials.",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        # Create Initial Empty Log Entry
        log_entry = UserScraperLogs.objects.create(
            user_linkedin_account=linkedin_account,
            scraper_logs=[],  # Start with empty list
            number_of_retries=0,
        )

        status_code = self.runScraper(flask_url, payload, attempts, log_entry, user)

        if status_code == 200:
            return build_response(
                message="Scrapper triggered successfully",
                status=True,
                status_code=status_code,
                http_status_code=status.HTTP_200_OK,
            )
        else:
            return build_response(
                message="Scrapper error occured",
                status=False,
                status_code=status_code,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class RunExternalScraperView(RunScraperView):
    """Triggers the external apply Flask service for non-easy-apply jobs."""

    def post(self, request):
        flask_url = os.getenv("EXTERNAL_APPLY_FLASK_URL")

        if not flask_url:
            return build_response(
                message="External Apply Flask Url not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        attempts = 1
        user_id = request.data.get("user_id")
        payload = {"user_id": user_id}

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        if not UserDetails.objects.filter(user_id=user).exists():
            return build_response(
                message="UserDetails not found. Please complete your details.",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        log_entry = UserScraperLogs.objects.create(
            user=user,
            scraper_logs=[],
            number_of_retries=0,
        )

        status_code = self.runScraper(flask_url, payload, attempts, log_entry, user)

        if status_code == 200:
            return build_response(
                message="External apply triggered successfully",
                status=True,
                status_code=status_code,
                http_status_code=status.HTTP_200_OK,
            )
        else:
            return build_response(
                message="External apply error occurred",
                status=False,
                status_code=status_code,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class SmoothApplyPromptView(APIView):
    """Returns the built prompt for a user without calling OpenAI."""

    def post(self, request):
        user_id = request.data.get("user_id")

        if not user_id:
            return build_response(
                message="user_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            common_questions, created = UserCommonQuestions.objects.get_or_create(user_id=user_id)
        except Exception:
            return build_response(
                message="Failed to retrieve common questions",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Retrieve or generate RAG
        userRagfiles = UserFilesRag.objects.filter(user_id=user_id).last()

        if not userRagfiles:
            try:
                logger.info(f"Generate RAG for User: {user_id}")
                s, message = generate_user_text_rag(user_id)
                if s:
                    userRagfiles = UserFilesRag.objects.filter(user_id=user_id).last()
            except Exception as e:
                logger.error(f"[RAG] Error for user {user_id}: {str(e)}")

        rag_text = ""
        if userRagfiles:
            try:
                kc = KnowledgeCenter(collection_name=str(userRagfiles.file_name))
                docs_rag = async_to_sync(kc.get_answer)(
                    query="user profile and experience",
                    similarity_ratio=5,
                    file_path=userRagfiles.file_path,
                )
                rag_text = "\n\n".join([doc["text"] for doc in docs_rag])
            except Exception as e:
                logger.error(f"[RAG] Failed to retrieve RAG docs for user {user_id}: {str(e)}")

        ai_prediction = getattr(common_questions, "answer_mode", None)
        if not ai_prediction:
            ai_prediction = "ai"

        common_q = getPromptAnswerFromCV(common_questions=common_questions)

        if ai_prediction == "ai":
            user_cv_text = getAIPredictionPrompt()
        else:
            user_cv_text = common_q

        if not user_cv_text:
            return build_response(
                message="User CV not found or empty",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        prompt = (
            f"{user_cv_text}\n\n"
            "Remember answer the Question based on the User CV's\n"
            f"\n\nContext : {rag_text}\n"
            "Answer in JSON format with the key 'answer'.\n"
            'Output as:  {"answer": { "string" }}'
        )

        return build_response(
            message="Prompt generated successfully",
            status=True,
            status_code=200,
            response={"prompt": prompt},
            http_status_code=status.HTTP_200_OK,
        )


class UserScraperLogsView(APIView):
    def get(self, request):
        try:
            user_id = request.user.id # request.query_params.get("user_id")
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return build_response(
                    message="User not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            linkedin_account = getattr(user, "userlinkedinaccountcredentials", None)
            if not linkedin_account:
                return build_response(
                    message="User linkedin account credentials not foundd",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            log_entry = UserScraperLogs.objects.filter(
                user_linkedin_account=linkedin_account
            ).latest("created_at")

            return build_response(
                message="Scraper log retrieved successfully",
                status=True,
                status_code=200,
                response={
                    "scraper_logs": log_entry.scraper_logs,
                    "number_of_retries": log_entry.number_of_retries,
                    "created_at": log_entry.created_at,
                    "updated_at": log_entry.updated_at,
                },
                http_status_code=status.HTTP_200_OK,
            )
        except UserScraperLogs.DoesNotExist:
            return build_response(
                message="No logs found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

class UserReportsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_id = request.user.id

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        try:
            report = UserReports.objects.get(user_id=user)
        except UserReports.DoesNotExist:
                return build_response(
                    message="No report found for user",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )
        
        data = {
            "reporting_frequency": report.reporting_frequency,
            "last_report": report.last_report,
            "delivered_on": report.delivered_on,
            "is_pending": report.is_pending,
            "email": user.email,
            "report_type": report.report_type
        }
        return build_response(
            message="Report fetched successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )

    def post(self, request):
        
        data = request.data
        freq = data.get("reporting_frequency", None)
        report_type = data.get("report_type", None)

        user_id = request.user.id
        
        # Enum validation
        if freq not in ReportingFrequency.values:
            return build_response(
                message="Invalid reporting frequency. Choose from daily, weekly, monthly.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        

        try:
            user = User.objects.get(id=user_id)
            report, _ = UserReports.objects.get_or_create(user_id=user)
            report.reporting_frequency = freq
            report.last_report = None
            report.delivered_on = None
            report.is_pending = True

            # Update report type if provided
            
            if report_type:
                if report_type not in ReportType.values:
                    return build_response(
                        message="Invalid report type. Choose from short, full.",
                        status=False,
                        status_code=400,
                        http_status_code=status.HTTP_400_BAD_REQUEST,
                    )
                report.report_type = report_type

            report.save()

            return build_response(
                message="Report settings saved successfully",
                status=True,
                status_code=201,
                http_status_code=status.HTTP_201_CREATED,
            )
        except Exception as e:
            return build_response(
                message="Failed to save report settings",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class GenerateReportView(APIView):

    def get(self, request):
        user_id = request.query_params.get("user_id")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response("User not found", False, 404, status.HTTP_404_NOT_FOUND)

        try:
            report_settings = UserReports.objects.get(user_id=user_id)
        except UserReports.DoesNotExist:
            return HttpResponse("<h2>No report settings found for this user.</h2>")

        frequency = report_settings.reporting_frequency.lower()
        report_type = report_settings.report_type.lower()
        now = timezone.now()

        # Calculate time window
        if frequency == "daily":
            start_date = now - timedelta(days=1)
        elif frequency == "weekly":
            start_date = now - timedelta(weeks=1)
        elif frequency == "monthly":
            start_date = now - timedelta(days=30)
        else:
            return HttpResponse("<h2>Invalid reporting frequency.</h2>")
        
        # Get all report-related values
        report_data = prepare_job_report_data(user_id, start_date)

        # Short report
        if report_type == "short":
            html = generate_report_html(
                frequency=frequency,
                start_date=start_date,
                now=now,
                report_data=report_data,
                report_type=report_type
            )
        else:
            html = generate_report_html(
                frequency=frequency,
                start_date=start_date,
                now=now,
                report_data=report_data,
                report_type=report_type
            )

        return HttpResponse(html)

class JobsLogs(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        job_id= request.data.get("job_id")
        user = request.user
        

        if not job_id:
            return build_response(
                message="job_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Get all logs for this user
            logs = AdditionalData.objects.filter(user_id=user.id , job_id=job_id)

            if not logs.exists():
                return build_response(
                    message="No logs found for this user and job",
                    status=False,
                    status_code=200,
                    http_status_code=status.HTTP_200_OK
                )

            # Convert queryset to list of dicts
            logs_list = [
                {
                    "job_id": log.job_id,
                    "user_id": log.user_id.id,
                    "additional_data": log.data_and_label,
                }
                for log in logs
            ]
            # print(logs_list)
            return build_response(
                message="Successfully Retrieved",
                status=True,
                status_code=200,
                response=logs_list,
                http_status_code=status.HTTP_200_OK
            )

        except Exception as e:
            return build_response(
                message=f"Error: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class PublicPlansView(APIView):
    permission_classes = []  # Public or Token-based
    authentication_classes = []

    def get(self, request):
        try:
            plans = Plans.objects.all().order_by("id")

            data = [
                {
                    "id": pl.id,
                    "name": pl.name,
                    "description": pl.description,
                    "price": pl.price,
                    "duration": pl.duration,
                }
                for pl in plans
            ]

            return build_response(
                message="Plans fetched successfully",
                status=True,
                status_code=200,
                response=data,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return build_response(
                message=f"Failed to fetch plans: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

# Create a plane filll by admin
@admin_required_class_view('manage_plans')
class AddPlanView(APIView):
    """
    Admin API to create a new plan.
    """
    # authentication_classes = [TokenAuthentication]
    # permission_classes = [IsAdminUser]

    def post(self, request):
        """
        Expects JSON:
        {
            "name": "Premium",
            "description": "Full access",
            "price": 49.99
        }
        """
        
        name = request.data.get("name")
        description = request.data.get("description")
        price = request.data.get("price")
        duration = request.data.get("duration")
        

        if not name or not description or price is None:
            return build_response(
                message="All fields (name, description, price) are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        
        valid_durations = [choice[0] for choice in DurationChoices.choices]

        if duration not in valid_durations:
            return build_response(
                message=f"Invalid duration. Use one of: {valid_durations}",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        # ---- ✅ Duplicate name check ----
        if Plans.objects.filter(name__iexact=name).exists():
            return build_response(
                message=f"A plan with the name '{name}' already exists.",
                status=False,
                status_code=409,  # Conflict
                http_status_code=status.HTTP_409_CONFLICT,
            )
        
        try:
            plan = Plans.objects.create(
                name=name,
                description=description,
                price=price,
                duration=duration
            )

            response_data = {
                "name": plan.name,
                "description": plan.description,
                "price": str(plan.price),
                "duration": plan.duration,

            }

            return build_response(
                message="Plan created successfully",
                status=True,
                status_code=201,
                response=response_data,
                http_status_code=status.HTTP_201_CREATED,
            )

        except Exception as e:
            return build_response(
                message="Failed to create plan",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def delete(self, request):
        plan_id = request.data.get("plan_id")
        if not plan_id:
            return build_response(
                message="plan_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            plan = Plans.objects.get(id=plan_id)
            plan.delete()
            return build_response(
                message="Plan deleted successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )
        except Plans.DoesNotExist:
            return build_response(
                message="Plan not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return build_response(
                message="Failed to delete plan",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    
    def put(self, request):
        """
        Edit an existing plan.
        JSON:
        {
            "plan_id": 1,
            "name": "Premium Plus",
            "description": "All features included",
            "price": 59.99,
            "duration": "1M"
        }
        """
        plan_id = request.data.get("plan_id")
        if not plan_id:
            return build_response(
                message="plan_id is required for update",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            plan = Plans.objects.get(id=plan_id)
        except Plans.DoesNotExist:
            return build_response(
                message="Plan not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        name = request.data.get("name", plan.name)
        description = request.data.get("description", plan.description)
        price = request.data.get("price", plan.price)
        duration = request.data.get("duration", plan.duration)

        valid_durations = [choice[0] for choice in DurationChoices.choices]
        if duration not in valid_durations:
            return build_response(
                message=f"Invalid duration. Use one of: {valid_durations}",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        plan.name = name
        plan.description = description
        plan.price = price
        plan.duration = duration
        plan.save()

        data = {
            "id": plan.id,
            "name": plan.name,
            "description": plan.description,
            "price": str(plan.price),
            "duration": plan.duration,
        }
        return build_response(
            message="Plan updated successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


class UserPlansSubscribingView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """
        Subscribe the current user to a plan.
        Expects: { "plan_id": X }
        """
        user = request.user
        plan_id = request.data.get("plan_id")
        
        if not plan_id:
            return build_response(
                message="plan_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Check if plan exists

        try:
            plan = Plans.objects.get(id=plan_id)
        except Plans.DoesNotExist:
            return build_response(
                message="Plan not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        # Check if user already has an active plan'
        try:
            user_plans = UserPlans.objects.filter(user=user, is_active=True).first()
        except UserPlans.DoesNotExist:
            return build_response(
                message="User dont have plans",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        if plan.name.lower() == PlanNames.BASIC.value.lower():
            used_free_before = UserPlans.objects.filter(
                user=user, plan__name__iexact=PlanNames.BASIC.value
            ).exists()

            if used_free_before:
                return build_response(
                    message="You have already used the free plan once.",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
        
        if plan.name.lower() == PlanNames.BASIC.value.lower():
            duration = timedelta(days=1)
        else:
            duration = timedelta(days=30)

        # User is going to Upgrade
        if user_plans:
            if user_plans.plan.name == PlanNames.PREMIUM.value:
                return build_response(
                    message="You are already on the highest plan",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            # Prevent Downgrade or same plan subscription
            current_plan = user_plans.plan
            plan_order = {
                PlanNames.BASIC.value: 1,
                PlanNames.STANDARD.value: 2,
                PlanNames.PREMIUM.value: 3,
            }
            
            current_order = plan_order[user_plans.plan.name]
            new_order = plan_order[plan.name]

            if new_order <= current_order:
                return build_response(
                    message="Cannot downgrade or subscribe to the same plan",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            
            # Upgrade User's plan
            user_plans.plan = plan

            user_plans.start_date = timezone.now()
            
            user_plans.end_date = timezone.now() + duration
            user_plans.is_active = True
            user_plans.is_cancelled = False  # Reset cancellation on upgrade
            user_plans.save()

        # Create new subscription
        else:
            # ✅ Create new subscription if user had none
            user_plans = UserPlans.objects.create(
                user=user,
                plan=plan,
                start_date=timezone.now(),
                end_date=timezone.now() + duration ,
                is_active=True,
                is_cancelled=False,
            )

        # Response data without duration
        response_data = {
            "user_id": user.id,
            "plan": {
                "id": plan.id,
                "name": plan.name,
                "description": plan.description,
                "price": str(plan.price),
            },
            "start_date": str(user_plans.start_date),
            "end_date": str(user_plans.end_date),
            "is_active": user_plans.is_active,
        }

        return build_response(
            message="Plan subscribed successfully",
            status=True,
            status_code=201,
            response=response_data,
            http_status_code=status.HTTP_201_CREATED,
        )
    
    def get(self, request):
        """
        Fetch the currently active plan for the logged-in user.
        """
        user = request.user

        # Get the active plan
        active_plan = UserPlans.objects.filter(user=user, is_active=True).first()
        if not active_plan or not active_plan.plan:
            return build_response(
                message="No active plan found for the user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        # Prepare response
        response_data = {
            "user_id": user.id,
            "plan": {
                "id": active_plan.plan.id,
                "name": active_plan.plan.name,
                "description": active_plan.plan.description,
                "price": str(active_plan.plan.price),
            },
            "start_date": str(active_plan.start_date),
            "end_date": str(active_plan.end_date),
            "is_active": active_plan.is_active,
        }

        return build_response(
            message="Active plan fetched successfully",
            status=True,
            status_code=200,
            response=response_data,
            http_status_code=status.HTTP_200_OK,
        )
    
    def put(self , request):
        """
        Cancel the current user's active plan.
        """

        user = request.user
        
        # Get the active plan
        try:
            active_plan = UserPlans.objects.filter(user=user, is_active=True).first()
        except UserPlans.DoesNotExist:
            return build_response(
                message="No active plan found to cancel",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        try:
            # Cancel the plan
            active_plan.is_active = False
            active_plan.is_cancelled = True
            active_plan.save()

            return build_response(
                message="Active plan cancelled successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            return build_response(
                message="Failed to cancel the active plan",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class UserCommonQuestionsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data or {}
        answer_mode = str(data.get("answer_mode", "ai")).lower()
        user = request.user

        if answer_mode not in ["ai", "semi"]:
            return build_response(
                message="Invalid answer_mode. Choose 'ai' or 'semi'.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            obj, created = UserCommonQuestions.objects.get_or_create(user=user)
            obj.answer_mode = answer_mode

            semi_fields = [
                    "relocate",
                    "start_date",
                    "experience_count",
                    # "travel",
                    # "work_authorization",
                    # "visa_sponsorship",
                    "disability_status",
                    # "reason_join",
                    # "future_sponsorship",
                    # "entertainment_objection",
                    # "additional_info",
                    "current_salary",
                    "expected_salary",
                    "bachelor_completed",
                    "english_level",
                ]


            if answer_mode == "semi":
                # partial update: only set what was sent
                for field in semi_fields:
                    if field in data:
                        setattr(obj, field, data[field] or None)
            else:  # answer_mode == "ai"
                # simple behavior: clear manual fields
                for field in semi_fields:
                    setattr(obj, field, None)
            # print({
            #     field.name: getattr(obj, field.name)
            #     for field in obj._meta.fields
            # })
            
            obj.save()

            http_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
            return build_response(
                message="Common questions saved successfully" if created else "Common questions updated successfully",
                status=True,
                status_code=http_code,
                response={"created": created, "answer_mode": obj.answer_mode},
                http_status_code=http_code,
            )

        except Exception as e:
            return build_response(
                message=f"Exception occurred: {e}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def get(self, request):
        user = request.user
        try:
            # get_or_create returns (instance, created)
            obj, created = UserCommonQuestions.objects.get_or_create(user=user)

            data = {
                "answer_mode": obj.answer_mode,
                "relocate": obj.relocate,
                "start_date": obj.start_date.isoformat() if obj.start_date else None,
                "experience_count": obj.experience_count,
                # "travel": obj.travel,
                # "work_authorization": obj.work_authorization,
                # "visa_sponsorship": obj.visa_sponsorship,
                "disability_status": obj.disability_status,
                # "reason_join": obj.reason_join,
                # "future_sponsorship": obj.future_sponsorship,
                # "entertainment_objection": obj.entertainment_objection,
                # "additional_info": obj.additional_info,
                "current_salary": obj.current_salary ,
                "expected_salary": obj.expected_salary , 
                "bachelor_completed": obj.bachelor_completed, 
                "english_level": obj.english_level ,
                "updated_at": obj.updated_at.isoformat() if obj.updated_at else None,
                "created_at": obj.created_at.isoformat() if obj.created_at else None,
            }   
            
            

            
            return build_response(
                message="Common questions fetched successfully",
                status=True,
                status_code=200,
                response=data,
                http_status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            # log if you have logger: logger.exception("CommonQuestions GET failed", exc_info=e)
            return build_response(
                message=f"Exception occurred: {e}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        

class UserAnalayticsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):

        user = request.user
        period = str(request.data.get("period", "all")).lower()
        page = int(request.data.get("page", 1))
        page_size = int(request.data.get("page_size", 10))
        filter_jobs = str(request.data.get("filter_jobs", "total_jobs"))
        # filter_location = str(request.data.get("filter_location", "all"))

        if period not in {"all", "daily", "weekly", "monthly"}:
            return build_response(
                message="Invalid period. Use: all, daily, weekly, monthly.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        
        # get the filter location from the perference 
        
        try:
            user_prefs = UserPreferences.objects.filter(user_id=user.id).first()

            # Default to "all" if no preference exists
            filter_location = (
                user_prefs.location_filter
                if user_prefs and user_prefs.location_filter
                else "all"
            )
            
            qs = UserJobs.objects.filter(user_id=user.id)  # ensure you use .id not instance
            
            if filter_location == LocationFilterChoices.SELECTED.value : # "selected":
                
                user_prefs = UserPreferences.objects.filter(user_id_id=user.id).first()
                
                if user_prefs and user_prefs.job_locations:
                    locations = user_prefs.job_locations
                    if isinstance(locations, str):
                        try:
                            locations = json.loads(locations)
                        except Exception:
                            locations = [locations]
                    

                    q_obj = Q()
                    for loc in locations:
                        if isinstance(loc, str) and loc.strip():
                            q_obj |= Q(location__icontains=loc)
                    qs = qs.filter(q_obj)

                else:
                    qs = qs.none()

            
            now = timezone.now()

            if period == "daily":
                last_24h = now - timedelta(hours=24)
                qs = qs.filter(updated_at__gte=last_24h)

            elif period == "weekly":
                start_of_week = now - timedelta(days=7)
                qs = qs.filter(updated_at__gte=start_of_week)

            elif period == "monthly":
                start_of_month = now - timedelta(days=30)
                qs = qs.filter(updated_at__gte=start_of_month)
            
            
            total_jobs = qs.count()
            easy_apply_qs = qs.filter(is_easy_apply=True)
            direct_qs = qs.filter(is_easy_apply=False)

            easy_total = easy_apply_qs.count()
            direct_total = direct_qs.count()

            successful_qs = easy_apply_qs.filter(status=JobStatus.APPLIED)
            in_progress_qs = easy_apply_qs.filter(status=JobStatus.IN_PROGRESS)
            failed_qs = easy_apply_qs.filter(status="Retry Scheduled")

             # counts
            
            successful = successful_qs.count()
            in_progress = in_progress_qs.count()
            failed = failed_qs.count()
            
            # pick queryset
            if filter_jobs == "total_jobs":
                filtered_qs = qs
            elif filter_jobs == "easy_apply":
                filtered_qs = easy_apply_qs
            elif filter_jobs == "external_apply":
                filtered_qs = direct_qs
            elif filter_jobs == "submitted":
                filtered_qs = successful_qs
            elif filter_jobs == "in_progress":
                filtered_qs = in_progress_qs
            elif filter_jobs == "Retry Scheduled":
                filtered_qs = failed_qs
            else:
                filtered_qs = qs

            # ORDER BY UPDATED DATE (Newest to Oldest)
            filtered_qs = filtered_qs.order_by("-updated_at")

            # pagination
            def paginate_queryset(queryset, page, page_size):
                paginator = Paginator(queryset, page_size)
                try:
                    page_obj = paginator.page(page)
                    return {
                        'items': list(page_obj.object_list.values(
                            "id", "job_title", "job_url", "company_name",
                            "company_url", "location", "work_type",
                            "posted_at", "status", "is_easy_apply"
                        )),
                        'total_count': paginator.count,
                        'total_pages': paginator.num_pages,
                        'current_page': page,
                        'has_next': page_obj.has_next(),
                        'has_previous': page_obj.has_previous(),
                    }
                except Exception as e:
                    logger.error(f"Pagination error: {e}")
                    traceback.print_exc()
                    return {
                        'items': [],
                        'total_count': 0,
                        'total_pages': 0,
                        'current_page': 1,
                        'has_next': False,
                        'has_previous': False,
                    }

            selected_list_paginated = paginate_queryset(filtered_qs, page, page_size)
            

            data = {
                "total_jobs": total_jobs,
                "easy_applied": {
                    "total": easy_total,
                    "successful": successful,
                    "in_progress": in_progress,
                    "failed": failed,
                },
                "direct_jobs": direct_total,
                "selected_list": selected_list_paginated['items'],
                "selected_list_pagination": {
                    'total_count': selected_list_paginated['total_count'],
                    'total_pages': selected_list_paginated['total_pages'],
                    'current_page': selected_list_paginated['current_page'],
                    'has_next': selected_list_paginated['has_next'],
                    'has_previous': selected_list_paginated['has_previous'],
                },
            }

            
            return build_response(
                message=f"User analytics ({period}) fetched successfully",
                status=True,
                status_code=200,
                response=data,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Exception occurred in analytics view: {e}")
            traceback.print_exc()
            return build_response(
                message=f"Exception occurred: {e}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class UserAccountStatusView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        
        try:
            has_cv = UserFiles.objects.filter(user_id=request.user).exists()

            linkedin = UserLinkedInAccountCredentials.objects.filter(user_id=request.user).first()
            has_linkedin = bool(linkedin and linkedin.is_authorized)

            has_active_subscription = UserPlans.objects.filter(
                user=request.user , is_active=True , is_cancelled=False
            ).exists()

            return build_response(
                message="Successfully return data",
                status=True,
                status_code=200,
                response={
                "has_cv": has_cv,
                "has_linkedin": has_linkedin,
                "has_active_subscription": has_active_subscription,
                 },
                http_status_code=status.HTTP_200_OK
            )
        
        except Exception as e:
            return build_response(
                message="Exception user account stataus ",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class GmailMessagesView(APIView):
    # authentication_classes = [TokenAuthentication]
    # permission_classes = [IsAuthenticated]

    def get(self , request):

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
                        response={"message": [] },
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

        # ✅ Always define creds_data
        creds_data = {
            "token": google_account.access_token,
            "refresh_token": google_account.refresh_token,
            "token_uri": "https://oauth2.googleapis.com/token",
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "scopes": settings.GOOGLE_GMAIL_SCOPES,
        }

        creds = Credentials(**creds_data)

        # ✅ Refresh only if expired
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

        # ✅ Return status response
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
    
    # ✅ NEW: DELETE endpoint to remove Gmail access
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


@admin_required_class_view('view_stats')
class UserStatsView(APIView):
    """
    Return simple analytics for admin dashboard
    """

    def get(self, request):
        try:
            # --- User stats ---
            total_users = User.objects.count()
            subscribed_users = UserPlans.objects.filter(is_active=True).values("user").distinct().count()
            unsubscribed_users = total_users - subscribed_users

            # --- Monthly revenue (current month only) ---
            today = now()
            start_of_month = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

            monthly_revenue = (
                UserPlans.objects.filter(
                    is_active=True,
                    created_at__gte=start_of_month,
                    created_at__lte=today,
                )
                .aggregate(total=Sum("plan__price"))
                .get("total") or 0
            )

            stats = {
                "total_users": total_users,
                "subscribed_users": subscribed_users,
                "unsubscribed_users": unsubscribed_users,
                "monthly_revenue": float(monthly_revenue),
            }

            return build_response(
                message="Admin stats fetched successfully",
                status=True,
                status_code=200,
                response=stats,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return build_response(
                message=f"Failed to fetch admin stats: {str(e)}",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class AdminUserPagination(PageNumberPagination):
    """Paginate users 10 per page"""
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


@admin_required_class_view('manage_users')
class AdminUsersView(APIView):
    """
    Admin endpoint for managing users

    GET /api/admin-users/?search=ali&page=1
    DELETE /api/admin-users/   { "user_id": 5 }
    """

    def get(self, request):
        """List users with joined UserDetails & UserPlans info"""
        try:
            search = request.GET.get("search", "")
            users = User.objects.select_related().order_by("-date_joined")

            # Optional search
            if search:
                users = users.filter(
                    Q(email__icontains=search)
                    | Q(userdetails__first_name__icontains=search)
                    | Q(userdetails__last_name__icontains=search)
                ).distinct()

            paginator = AdminUserPagination()
            page = paginator.paginate_queryset(users, request)

            user_data = []
            for user in page:
                # Get user details (name)
                details = UserDetails.objects.filter(user_id=user).first()

                if details:
                    try:
                        first_name = safe_b64decode(details.first_name) if details.first_name else ""
                        last_name = safe_b64decode(details.last_name) if details.last_name else ""
                    except Exception:
                        # fallback if string isn’t actually base64
                        first_name = details.first_name or ""
                        last_name = details.last_name or ""
                else:
                    first_name = ""
                    last_name = ""

                full_name = f"{first_name} {last_name}".strip() or "—"
                
                # first_name = details.first_name if details else ""
                # last_name = details.last_name if details else ""
                # full_name = f"{first_name} {last_name}".strip() or "—"
                
                # Get active plan
                user_plan = (
                    UserPlans.objects.select_related("plan")
                    .filter(user=user)
                    .order_by("-created_at")
                    .first()
                )

                if user_plan:

                    plan_info = {
                        "plan_name": user_plan.plan.name,
                        "price": str(user_plan.plan.price),
                        "duration": user_plan.plan.duration,
                        "is_active": user_plan.is_active if user_plan.is_active else "Deactive" ,
                        "is_cancelled": user_plan.is_cancelled,
                        "end_date": user_plan.end_date,
                    }
                else:
                    plan_info = None

                user_data.append(
                    {
                        "id": user.id,
                        "email": user.email,
                        "name": full_name,
                        "is_active": user.is_active,
                        "date_joined": user.date_joined,
                        "plan": plan_info,
                    }
                )

            return paginator.get_paginated_response(user_data)

        except Exception as e:
            return build_response(
                message=f"Failed to fetch users: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def delete(self, request):
        """Delete a user by ID (and cascade all related data)"""
        try:
            user_id = request.data.get("user_id") or request.GET.get("user_id")
            if not user_id:
                return build_response(
                    message="Missing user_id",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            user = User.objects.filter(id=user_id).first()
            if not user:
                return build_response(
                    message="User not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Delete cascades to UserPlans and UserDetails due to FK
            user_email = user.email
            user.delete()

            return build_response(
                message=f"User '{user_email}' and related data deleted successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return build_response(
                message=f"Failed to delete user: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
@admin_required_class_view('manage_users')
class UserRagFilesView(APIView):

    """
    Endpoint to manually trigger RAG file generation for a user
    POST /api/admin/build-rag/  { "user_id": 5 }
    """

    def post(self, request):
        try:
            user_id = request.data.get("user_id")
            logger.info(f"User ID for RAG generation: {user_id}")
            if not user_id:
                return build_response(
                    message="Missing user_id",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            user = User.objects.filter(id=user_id).first()
            if not user:
                return build_response(
                    message="User not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Trigger RAG generation task
            s , message = generate_user_text_rag(user.id)

            return build_response(
                message=f"RAG file generation triggered for user ID {user.id} successfully: {message}",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return build_response(
                message=f"Failed to trigger RAG generation: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        

@admin_required_class_view('manage_users')
class UserSteelProfileView(APIView):
    # permission_classes = [IsAuthenticated]

    # -------------------------------------------------
    # 🔍 GET → Return a user's profile_id (using user_id)
    # -------------------------------------------------
    def get(self, request):
        try:
            user_id = request.query_params.get("user_id")

            if not user_id:
                return build_response(
                    message="user_id is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return build_response(
                    message="User not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            profile_id = get_profile_id(user)

            return build_response(
                message="Steel profile retrieved successfully",
                status=True,
                status_code=200,
                response={"profile_id": profile_id},
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return build_response(
                message=f"Failed to retrieve steel profile: {e}",
                status=False,
                status_code=500,
                response=None,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    # -------------------------------------------------
    # 📝 POST → Save or update profile_id (using user_id)
    # -------------------------------------------------
    def post(self, request):
        try:
            user_id = request.data.get("user_id")
            profile_id = request.data.get("profile_id")

            if not user_id:
                return build_response(
                    message="user_id is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            if not profile_id:
                return build_response(
                    message="profile_id is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return build_response(
                    message="User not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )

            # Save the profile ID
            profile = save_profile_id(user, profile_id)

            return build_response(
                message="Steel profile saved successfully",
                status=True,
                status_code=200,
                response={"profile_id": profile.profile_id},
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return build_response(
                message=f"Failed to save steel profile: {e}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
