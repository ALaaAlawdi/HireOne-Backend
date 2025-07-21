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
import re
from .models import UserFiles, UserPreferences
from django.conf import settings
from django.core.mail import EmailMessage
from rest_framework.permissions import IsAuthenticated
from .models import (
    UserFiles,
    User,
    UserPreferences,
    UserDetails,
    UserExperience,
    UserFiles,
    UserCertifications,
    UserJobs,
    UserProjects,
    AdditionalData,
)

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
    UserExperience,
    UserProjects,
    UserCertifications,
    UserJobs,
    ReportingFrequency,
    UserReports,
    UserScraperLogs,
)
from .utils import (build_response, openai_chat , read_pdf ,build_prompt_resume_extraction , save_extracted_resume_info , generate_reference, 
                    build_prompt_user_preferences , extract_valid_json , save_jobs_from_response, generate_report_html, get_user_preferences_form_html, 
                    get_user_cv_text, send_login_error_email, generate_manual_preferences_email, safe_b64encode, safe_b64decode
                )
from .verify_linkedin_credentials import test_linkedin_credentials
from google_auth_oauthlib.flow import Flow
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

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
            print(e)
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
        request.session["oauth_state"] = state
        return build_response(
            message="Google SignIn Process",
            status=True,
            status_code=200,
            response={"auth_url": auth_url},
            http_status_code=status.HTTP_200_OK,
        )

    def get(self, request):
        state = request.session.get("oauth_state")
        code = request.GET.get("code", None)
        if not code:
            return build_response(
                message="Missing OAuth code.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not state:
            return build_response(
                message="Missing OAuth state.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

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
        try:
            idinfo = id_token.verify_oauth2_token(
                flow.credentials.id_token,
                google_requests.Request(),
                settings.GOOGLE_CLIENT_ID,
            )
        except ValueError as e:
            return build_response(
                message="Invalid ID token.",
                status=False,
                status_code=400,
                response={"error": str(e)},
                http_status_code=status.HTTP_400_BAD_REQUEST,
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

        return build_response(
            message="Signup successful",
            status=True,
            status_code=201,
            response={"token": token.key},
            http_status_code=status.HTTP_201_CREATED,
        )

class UserSignupView(APIView):
    def post(self, request):
        email = request.data.get("email")
        username = request.data.get("username")
        password = request.data.get("password")

        if not email or not username or not password:
            return build_response(
                message="Missing required fields",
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
            user = User.objects.get(email=email)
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
                response={"token": token.key, "user_id": user.id},
                http_status_code=status.HTTP_200_OK,
            )
        return build_response(
            message="Incorrect password",
            status=False,
            status_code=400,
            http_status_code=status.HTTP_400_BAD_REQUEST,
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

            if test_linkedin_credentials(data["linkedin_email"], data["linkedin_password"]) is True:
                account, _ = UserLinkedInAccountCredentials.objects.get_or_create(user_id=request.user)
                account.linkedin_email = safe_b64encode(unquote(data["linkedin_email"]))
                account.linkedin_password = safe_b64encode(unquote(data["linkedin_password"]))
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

        account = UserLinkedInAccountCredentials.objects.get(user_id=request.user)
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
        user_id = request.query_params.get('user_id')
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        
        account = UserLinkedInAccountCredentials.objects.get(user_id=user)
        if not account:
            return build_response(
                message="No LinkedIn credentials found",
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

        account = UserLinkedInAccountCredentials.objects.get(user_id=user)
        if not account:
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
        cv = UserFiles.objects.filter(user_id=request.user).first()
        if not cv:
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
    
class ScraperViewToGetUserResume(APIView):
    def get(self, request):
        user_id = request.query_params.get('user_id')

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        cv = UserFiles.objects.filter(user_id=user).first()
        if not cv:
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
    def post(self, request):
        try:
            user_id = request.data.get("user_id")
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return build_response(
                    message="User not found",
                    status=False,
                    status_code=404,
                    http_status_code=status.HTTP_404_NOT_FOUND,
                )
            
            user_file = UserFiles.objects.filter(user_id=user).first()
            file_path = user_file.resumePath
            # If resumePath is not absolute, join with MEDIA_ROOT
            if not os.path.isabs(file_path):
                file_path = os.path.join(settings.MEDIA_ROOT, file_path)

            text = read_pdf(file_path)
            prompt = build_prompt_resume_extraction(text)
            openai_response = openai_chat(prompt)
            extracted = extract_valid_json(openai_response)

        except Exception as e:
            return build_response(
                message=f"Failed to extract or parse resume info: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        check, message = save_extracted_resume_info(user, extracted)
        if check is True:
            return build_response(
                message=message,
                status=True,
                status_code=200,
                response=extracted,
                http_status_code=status.HTTP_200_OK,
            )
        else:
            return build_response(
                message=message,
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class GenerateUserPreferencesView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):

        # Gather user info from DB
        try:
            user_details = UserDetails.objects.filter(user_id=request.user).first()
            skills = json.loads(base64.decode(user_details.user_skills)) if user_details and user_details.user_skills else []
            experience = list(
                UserExperience.objects.filter(user_id=request.user).values()
            )
            projects = list(UserProjects.objects.filter(user_id=request.user).values())
            certifications = list(
                UserCertifications.objects.filter(user_id=request.user).values()
            )
        except Exception as e:
            return build_response(
                message=f"Error fetching user data: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Build prompt and get GPT response
        prompt = build_prompt_user_preferences(
            user_details.__dict__ if user_details else {},
            skills,
            experience,
            projects,
            certifications,
        )
        try:
            gpt_response = openai_chat(prompt)
            # Clean up response if needed
            if gpt_response.strip().startswith("```json"):
                gpt_response = gpt_response.strip().split("```json")[-1].split("```")[0]
            start = gpt_response.find("{")
            end = gpt_response.rfind("}")
            if start != -1 and end != -1:
                gpt_response = gpt_response[start : end + 1]
            # validate_response = extract_valid_json(gpt_response)
            preferences = json.loads(gpt_response)
        except Exception as e:
            return build_response(
                message=f"Failed to parse GPT response: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Save to UserPreferences
        try:
            UserPreferences.objects.update_or_create(
                user_id=request.user, defaults=preferences
            )
        except Exception as e:
            return build_response(
                message=f"Failed to save preferences: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return build_response(
            message="User preferences generated and saved successfully",
            status=True,
            status_code=200,
            response=preferences,
            http_status_code=status.HTTP_200_OK,
        )


# input list jobs
class JobSearchEasyApplyView(APIView):
    def post(self, request):
        location = request.data.get("location", "")

        # Validate input
        if not location:
            return build_response(
                message="location is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Get job titles from UserPreferences
        job_titles, error = None, None
        if error:
            return build_response(
                message=error,
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        # Filter out empty job titles
        job_titles = [title for title in job_titles if title]
        if not job_titles:
            return build_response(
                message="No valid job titles found",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        # Prepare API request
        api_url = "https://linkedin-data-scraper-api1.p.rapidapi.com/jobs/search"
        headers = {
            "x-rapidapi-key": os.getenv("api_key"),
            "x-rapidapi-host": "linkedin-data-scraper-api1.p.rapidapi.com",
        }
        results = []
        for title in job_titles:
            params = {
                "keywords": title,
                "location": location,
                "page_number": 1,
                "easy_apply": "true",
                "under_10_applicants": "true",
            }
            try:
                response = requests.get(
                    api_url, headers=headers, params=params, timeout=10
                )
                response.raise_for_status()
                data = response.json()
                results.append(
                    {
                        "title": title,
                        "jobs": data.get(
                            "jobs", data
                        ),  # adapt this if the API response structure is different
                    }
                )
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:
                    results.append(
                        {
                            "title": title,
                            "error": "Rate limit exceeded. Please try again later.",
                        }
                    )
                else:
                    results.append({"title": title, "error": str(e)})

        if not isinstance(results, list) or not results:
            return build_response(
                message="No jobs found or invalid response from job search.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        print(results)
        # Save jobs to UserJobs model
        success, msg = save_jobs_from_response(request.user, results, True)
        if not success:
            return build_response(
                message=msg,
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        return build_response(
            message="Job search completed",
            status=True,
            status_code=200,
            response={"results": results},
            http_status_code=status.HTTP_200_OK,
        )


class JobNotEasyApplyView(APIView):
    def post(self, request):
        location = request.data.get("location", "")

        # Validate input
        if not location:
            return build_response(
                message="location is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Get job titles from UserPreferences
        job_titles, error = None, None
        if error:
            return build_response(
                message=error,
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        # Filter out empty job titles
        job_titles = [title for title in job_titles if title]
        if not job_titles:
            return build_response(
                message="No valid job titles found",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        # Prepare API request
        api_url = "https://linkedin-data-scraper-api1.p.rapidapi.com/jobs/search"
        headers = {
            "x-rapidapi-key": os.getenv("api_key"),
            "x-rapidapi-host": "linkedin-data-scraper-api1.p.rapidapi.com",
        }
        results = []
        for title in job_titles:
            params = {
                "keywords": title,
                "location": location,
                "page_number": 1,
                "easy_apply": "false",
                "under_10_applicants": "true",
            }
            try:
                response = requests.get(
                    api_url, headers=headers, params=params, timeout=10
                )
                response.raise_for_status()
                data = response.json()
                results.append(
                    {
                        "title": title,
                        "jobs": data.get(
                            "jobs", data
                        ),  # adapt this if the API response structure is different
                    }
                )
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:
                    results.append(
                        {
                            "title": title,
                            "error": "Rate limit exceeded. Please try again later.",
                        }
                    )
                else:
                    results.append({"title": title, "error": str(e)})

        if not isinstance(results, list) or not results:
            return build_response(
                message="No jobs found or invalid response from job search.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        # Save jobs to UserJobs model
        success, msg = save_jobs_from_response(request.user, results, False)

        if not success:
            return build_response(
                message=msg,
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        return build_response(
            message="Job search completed",
            status=True,
            status_code=200,
            response={"results": results},
            http_status_code=status.HTTP_200_OK,
        )


class UserPreferencesView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data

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
        if not data.get("current_salary"):
            return build_response(
                message="Current salary is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("expected_salary"):
            return build_response(
                message="Expected salary is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not data.get("notice_period"):
            return build_response(
                message="Notice period is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        if data.get("ai_prediction") is None:
            return build_response(
                message="AI prediction is required",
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
                "current_salary": data.get("current_salary"),
                "expected_salary": data.get("expected_salary"),
                "notice_period": data.get("notice_period"),
                "ai_prediction": data.get("ai_prediction"),
            },)

            ai_prediction = data.get("ai_prediction")
            if ai_prediction is False:
                email = EmailMessage(
                    subject="HireOne Details Form",
                    body=generate_manual_preferences_email(),
                    to=[request.user.email],
                    from_email='support@igniteai.ai'
                )
                email.content_subtype = "html"
                email.send(fail_silently=False)
                return build_response(
                    message="Sent User Email successfully",
                    status=True,
                    status_code=201,
                    http_status_code=status.HTTP_201_CREATED,
                )
            else:
               return build_response(
                    message="Preferences successfully saved with AI prediction",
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
            "current_salary": preferences.current_salary,
            "expected_salary": preferences.expected_salary,
            "notice_period": preferences.notice_period,
            "headline": preferences.headline,
            "cover_letter": preferences.cover_letter,
            "summary": preferences.summary,
            "ai_prediction": preferences.ai_prediction,
            "total_experience": preferences.total_experience,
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
            preferences = UserPreferences.objects.get(user_id=user)
        except UserPreferences.DoesNotExist:
            return build_response(
                message="User preferences not found. Please complete preferences first.",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        # Only proceed if AI prediction is disabled
        if preferences.ai_prediction:
            return build_response(
                message="AI prediction is enabled. Manual form entry is disabled.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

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
        if not data.get("years_of_experience"):
            return build_response(
                message="Years of experience is required",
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
            user_skills = [unquote(skill).strip() for skill in user_skills_raw.split(",") if skill.strip()]
        elif isinstance(user_skills_raw, list):
            # If it's already a list, just unquote each
            user_skills = [unquote(skill).strip() for skill in user_skills_raw if skill.strip()]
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
        preferences.total_experience = data.get("years_of_experience")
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

        details = UserDetails.objects.get(user_id=user)
        preferences = UserPreferences.objects.get(user_id=user)
        if not details or not preferences:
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
            "total_experience": preferences.total_experience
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
                message="Question and user_id are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Get user CV/profile text
        user_cv_text = get_user_cv_text(user_id)

        # Build the prompt
        prompt = (
            f"{user_cv_text}\n\n"
            "Remember answer the Quetion based on the User CV's\n"
            f"\n\nQuestion: {question}\n"
            "Answer in JSON format with the key 'answer'.\n"
            'Output as:  {"answer": { "string" }}'
        )

        # Get answer from OpenAI
        try:
            answer = openai_chat(prompt)
            # validate the answer format
            answer = extract_valid_json(answer)
            return Response({"answer": answer})
        except Exception as e:
            return Response({"error": str(e)}, status=500)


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
                    description=item.get("description"),
                    status="not applied",  # always not applied regardless of input
                    is_easy_apply=item.get("is_easy_apply"),
                )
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

        jobs = UserJobs.objects.filter(user_id=user).order_by("-id")

        if not jobs:
            return build_response(
                message="List of jobs not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        job_list = []
        for job in jobs:
            job_list.append(
                {
                    "id": job.id,
                    "job_title": job.job_title,
                    "company_name": job.company_name,
                    "company_url": job.company_url,
                    "location": job.location,
                    "job_url": job.job_url,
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
            response={"jobs": job_list},
            http_status_code=status.HTTP_200_OK,
        )

    def put(self, request):
        data = request.data
        job_id = data.get("job_id")
        new_status = data.get("status")
        user_id = data.get("user_id")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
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

        job = UserJobs.objects.get(id=job_id, user_id=user)
        if not job:
            return build_response(
                message="Job not found for the current user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        job.status = new_status
        job.save()

        return build_response(
            message="Job status updated successfully",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK,
        )


class RunScraperView(APIView):

    def runScraper(self, flask_url, payload, attempts, log_entry, user: User):
        error_logs = []
        email_sent = True

        for i in range(attempts):
            try:
                error_flag = 0
                print(f"👤 Starting job for user Attempt #{i+1}...")
                response = requests.post(flask_url, json=payload)
                
                data = response.json()
                if response.status_code == 200 and data and "results" in data:
                    for job in data["results"]:
                        if "error" in job:
                            
                            error_logs.append({
                                f"error_at_attempt_{i+1}": job["error"],
                                "job_title": job.get("job_title")
                            })
                            error_flag += 1

                            if "not available" in job["error"]:
                                match = re.search(r"API error for '(.+?)':", job["error"])
                                label = match.group(1) if match else "unknown_label"

                                AdditionalData.objects.create(
                                    user_id = user,
                                    job = UserJobs.objects.get(id=job["job_id"]),
                                    data_and_label = {label: None}
                                )
                    
                    if error_flag == 0:
                        log_entry.scraper_logs = error_logs
                        log_entry.updated_at = timezone.now()
                        log_entry.number_of_retries = attempts
                        log_entry.save()
                        print(f"✅ Finished job with no errors")
                        return   

                elif data:
                    status = data["status"]
                    error = data["error"]
                    is_system_failure = data["is_system_failure"]
                    error_logs.append({f"error_at_attempt_{i+1}": error, "status": status, "is_system_failure": is_system_failure})

                    if not email_sent and is_system_failure is False:
                        send_login_error_email(user.email, error)
                        email_sent = True

            except requests.exceptions.RequestException as e:
                error_logs.append({f"error_at_attempt_{i+1}": "could not establish connection to scraper", "status": "failed", "is_system_failure" : True})
                log_entry.updated_at = timezone.now()
                log_entry.number_of_retries = i + 1
                log_entry.save()

        log_entry.scraper_logs = error_logs
        log_entry.updated_at = timezone.now()
        log_entry.number_of_retries = i + 1
        log_entry.save()

        return 500
        
    def post(self, request):
        flask_url = "http://127.0.0.1:5000/easy-apply"
        attempts = 1

        user_id = request.data.get("user_id")
        payload = { 
            "user_id": user_id
        }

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
                http_status_code=status.HTTP_404_NOT_FOUND
            )

        # Check for LinkedIn credentials
        linkedin_account = getattr(user, "userlinkedinaccountcredentials", None)
        if not linkedin_account or not linkedin_account.is_authorized:
            return build_response(
                message="Invalid LinkedIn Credentials.",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )

        # Create Initial Empty Log Entry
        log_entry = UserScraperLogs.objects.create(
            user_linkedin_account=linkedin_account,
            scraper_logs=[],  # Start with empty list
            number_of_retries=0,
        )

        status_code = self.runScraper(flask_url, payload, attempts, log_entry,user)

        if status_code == 200:
            return build_response(
                message="Scrapper triggered successfully",
                status=True,
                status_code=status_code,
                http_status_code=status.HTTP_200_OK,
            )
        else:
            return build_response(
            message= "Scrapper error occured",
            status=False,
            status_code=status_code,
            http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class UserScraperLogsView(APIView):
    def get(self, request):
        try:
            user_id = request.query_params.get('user_id')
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
                    http_status_code=status.HTTP_404_NOT_FOUND
                )

            log_entry = UserScraperLogs.objects.filter(user_linkedin_account=linkedin_account).latest('created_at')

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

        report = UserReports.objects.get(user_id=user)
        if not report:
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
        freq = data.get("reporting_frequency")
        user_id = data.get("user_id")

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
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            report, _ = UserReports.objects.get_or_create(user_id=user)
            report.reporting_frequency = freq
            report.last_report = None
            report.delivered_on = None
            report.is_pending = True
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
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            report_settings = UserReports.objects.get(user_id=user)
        except UserReports.DoesNotExist:
            return HttpResponse("<h2>No report settings found for this user.</h2>")

        frequency = report_settings.reporting_frequency.lower()
        now = timezone.now()

        if frequency == "daily":
            start_date = now - timedelta(days=1)
        elif frequency == "weekly":
            start_date = now - timedelta(weeks=1)
        elif frequency == "monthly":
            start_date = now - timedelta(days=30)
        else:
            return HttpResponse("<h2>Invalid reporting frequency.</h2>")

        jobs = UserJobs.objects.filter(user_id=user, created_at__gte=start_date)
        total_jobs = jobs.count()

        easy_apply_jobs = jobs.filter(is_easy_apply=True)
        applied_easy = easy_apply_jobs.filter(status=True).count()
        non_easy_apply_jobs = jobs.filter(is_easy_apply=False)

        html = generate_report_html(
            frequency,
            start_date,
            now,
            total_jobs,
            applied_easy,
            non_easy_apply_jobs,
        )

        return HttpResponse(html)
