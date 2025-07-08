from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.http import HttpResponse
from django.utils import timezone
from datetime import timedelta
from rest_framework.authtoken.models import Token
from rest_framework.views import APIView
from rest_framework import status
import requests
import dotenv
import os 
import json 
from .serializers import SignupSerializer
from .utils import (build_response, build_prompt_title_jobs, openai_chat ,
                     read_pdf ,build_prompt_resume_extraction , save_extracted_resume_info , generate_reference , 
                     get_info_for_jobstiltes , build_prompt_user_preferences , extract_valid_json , save_jobs_from_response )
from .models import UserFiles, UserPreferences
from django.conf import settings
import os 
from rest_framework.permissions import IsAuthenticated
from .models import UserFiles, User , UserAccounts , UserPreferences , UserDetails ,  UserExperience, UserFiles ,  UserCertifications ,  UserEducation,  UserJobs,   UserProjects
import logging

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
    UserEducation,
    UserCertifications,
    UserJobs,
    ReportingFrequency,
    UserReports,
)
from .utils import build_response, generate_reference
import os, requests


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
        required_fields = ["linkedin_email", "linkedin_password"]

        for field in required_fields:
            if not data.get(field):
                return build_response(
                    message=f"{field} is required",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

        try:
            account, _ = UserLinkedInAccountCredentials.objects.get_or_create(user_id=request.user)
            account.linkedin_email = data['linkedin_email']
            account.linkedin_password = data['linkedin_password']
            account.save()

            return build_response(
                message="LinkedIn credentials saved successfully",
                status=True,
                status_code=201,
                http_status_code=status.HTTP_201_CREATED,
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
            "linkedin_email": account.linkedin_email,
            "linkedin_password": account.linkedin_password,
        }

        return build_response(
            message="Credentials retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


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
            message="File uploaded and saved successfully",
            status=True,
            status_code=201,
            response={"reference": reference},
            http_status_code=status.HTTP_201_CREATED,
        )

    def get(self, request):
        cv = UserFiles.objects.filter(user_id=request.user).first()
        if not cv:
            return build_response(
                message="user_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        # 1. Get the latest UserFiles record for the user
        try:
            user = User.objects.get(id=user_id)
            user_file = UserFiles.objects.filter(user_id=user).latest('id')
        except User.DoesNotExist:
            return build_response(
                message="User not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )
        except UserFiles.DoesNotExist:
            return build_response(
                message="No resume file found for this user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )

        # 2. Read the PDF file
        text = read_pdf(user_file.resumePath)
        if not text:
            return build_response(
                message="Could not read PDF file",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # 3. Build prompt and get OpenAI response
        prompt = build_prompt_resume_extraction(text)
        openai_response = openai_chat(prompt)
        print("OpenAI response:", openai_response)

        # 4. Parse OpenAI response (strip code block if present)
        try:
            # Remove markdown code block if present
            if openai_response.strip().startswith("```json"):
                openai_response = openai_response.strip().split("```json")[-1].split("```")[0]
            # Try to find the first and last curly braces to extract JSON
            start = openai_response.find('{')
            end = openai_response.rfind('}')
            if start != -1 and end != -1:
                openai_response = openai_response[start:end+1]
            extracted = json.loads(openai_response)
        except Exception as e:
            return build_response(
                message=f"Failed to parse OpenAI response: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        check , message = save_extracted_resume_info(user_id, extracted)
        if check is True:
            return build_response(
                message=message,
                status=True,
                status_code=200,
                response={"extracted_info": extracted},
                http_status_code=status.HTTP_200_OK
            )
        else:
            return build_response(
                message=message,
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

# This view generates job titles based on user profile information
class GenerateJobTitlesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user_id = request.data.get('user_id')
        if not user_id:
            return build_response(
                message="user_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        profile_data, error = get_info_for_jobstiltes(user_id)
        if error:
            return build_response(
                message=error,
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        summary = profile_data["summary"]
        skills = profile_data["skills"]
        # experience = profile_data["experience"]
        projects = profile_data["projects"]

        if not all([summary, skills,  projects]): # experience,
            return build_response(
                message="User profile data incomplete (summary, skills, experience, projects required)",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        prompt = build_prompt_title_jobs(summary, skills, projects) # experience, 
        try:
            job_titles_response = openai_chat(prompt)
        except Exception as e:
            return build_response(
                message=f"Error generating job titles: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        # validate json response
        try:
            job_titles_json = extract_valid_json(job_titles_response)
            job_titles = job_titles_json.get("job_titles", [])
        except ValueError as e:
            return build_response(
                message=f"Error parsing job titles: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        # Update or create UserPreferences with the new job titles
        try:
            user = User.objects.get(id=user_id)
            UserPreferences.objects.update_or_create(
                user_id=user,
                defaults={"job_titles": job_titles}
            )
        except Exception as e:
            return build_response(
                message=f"Failed to update UserPreferences: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        return build_response(
            message="Job titles generated successfully",
            status=True,
            status_code=200,
            response={"job_titles": job_titles},
            http_status_code=status.HTTP_200_OK
        )

class GenerateUserPreferencesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user_id = request.data.get('user_id')
        if not user_id:
            return build_response(
                message="user_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        # Gather user info from DB
        try:
            user_details = UserDetails.objects.filter(user_id=user_id).first()
            skills = user_details.user_skills if user_details else []
            # experience = list(UserExperience.objects.filter(user_id=user_id).values())
            projects = list(UserProjects.objects.filter(user_id=user_id).values())
            certifications = list(UserCertifications.objects.filter(user_id=user_id).values())
        except Exception as e:
            return build_response(
                message=f"Error fetching user data: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # Build prompt and get GPT response
        prompt = build_prompt_user_preferences(
            user_details.__dict__ if user_details else {},
            skills,
            # experience,
            projects,
            certifications
        )
        try:
            gpt_response = openai_chat(prompt)
            # Clean up response if needed
            if gpt_response.strip().startswith("```json"):
                gpt_response = gpt_response.strip().split("```json")[-1].split("```")[0]
            start = gpt_response.find('{')
            end = gpt_response.rfind('}')
            if start != -1 and end != -1:
                gpt_response = gpt_response[start:end+1]
            preferences = json.loads(gpt_response)
        except Exception as e:
            return build_response(
                message=f"Failed to parse GPT response: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # Save to UserPreferences
        try:
            user = User.objects.get(id=user_id)
            UserPreferences.objects.update_or_create(
                user_id=user,
                defaults=preferences
            )
        except Exception as e:
            return build_response(
                message=f"Failed to save preferences: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return build_response(
            message="User preferences generated and saved successfully",
            status=True,
            status_code=200,
            response=preferences,
            http_status_code=status.HTTP_200_OK
        )

# input list jobs 
class JobSearchView(APIView):
    def post(self, request):
        job_titles = request.data.get('job_titles', [])
        location = request.data.get('location', '')
        user_id = request.data.get('user_id')

        if not job_titles or not location:
            return build_response(
                message="job_titles (list) and location are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        api_url = "https://linkedin-data-scraper-api1.p.rapidapi.com/jobs/search"
        headers = {
            'x-rapidapi-key': os.getenv('api_key'),
            'x-rapidapi-host': "linkedin-data-scraper-api1.p.rapidapi.com"
        }
        results = []
        for title in job_titles:
            params = {
                "keywords": title,
                "location": location,
                "page_number": 1,
                "easy_apply": "true",
                "under_10_applicants": "true"
            }
            try:
                response = requests.get(api_url, headers=headers, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                results.append({
                    "title": title,
                    "jobs": data.get("jobs", data)  # adapt this if the API response structure is different
                })
            except Exception as e:
                results.append({
                    "title": title,
                    "error": str(e)
                })
        success, msg = save_jobs_from_response(user_id, results)
        if not success:
            return build_response(message=msg, status=False, status_code=400, http_status_code=status.HTTP_400_BAD_REQUEST)
        
        return build_response(
            message="Job search completed",
            status=True,
            status_code=200,
            response={"results": results},
            http_status_code=status.HTTP_200_OK
        )

# class ExtractAndSaveResumeView(APIView):
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         user_id = request.data.get('user_id')
#         if not user_id:
#             return build_response(
#                 message="user_id is required",
#         reference = generate_reference(request.user.id, uploaded_file)
#         if not reference:
#             return build_response(
#                 message="Failed to generate reference",
#                 status=False,
#                 status_code=500,
#                 http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
#             )

#         try:
#             # Save the file info in UserFiles model
#             UserFiles.objects.create(
#                 user_id=request.user,
#                 resumePath=reference,
#                 resumeName=uploaded_file.name
#             )
#         except Exception as e:
#             return build_response(
#                 message="Failed to save CV record",
#                 status=False,
#                 status_code=500,
#                 response={"error": str(e)},
#                 http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
#             )

#         return build_response(
#             message="CV uploaded successfully",
#             status=True,
#             status_code=201,
#             response={"reference": reference},
#             http_status_code=status.HTTP_201_CREATED
#         )

    
# class RetrieveCVView(APIView):
#     authentication_classes = [TokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         reference = request.data.get('reference')
#         user_id = request.data.get('user_id')
#         if not reference:
#             return build_response(
#                 message="Missing reference",
#                 status=False,
#                 status_code=400,
#                 http_status_code=status.HTTP_400_BAD_REQUEST
#             )

#         # 1. Get the latest UserFiles record for the user
#         try:
#             user_file = UserFiles.objects.filter(user_id=user_id).latest('id')
#         except UserFiles.DoesNotExist:
#             return build_response(
#                 message="No resume file found for this user",
#         try:
#             cv = UserFiles.objects.get(user_id=request.user, resumePath=reference)
#         except UserFiles.DoesNotExist:
#             return build_response(
#                 message="CV not found",
#                 status=False,
#                 status_code=404,
#                 http_status_code=status.HTTP_404_NOT_FOUND
#             )
        

#         # 2. Read the PDF file
#         text = read_pdf(user_file.resumePath)
#         if not text:
#             return build_response(
#                 message="Could not read PDF file",
#                 status=False,
#                 status_code=500,
#                 http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
#             )

#         # 3. Build prompt and get OpenAI response
#         prompt = build_prompt_resume_extraction(text)
#         openai_response = openai_chat(prompt)
#         print("OpenAI response:", openai_response)

#         try:
#             data = json.loads(openai_response)
#             print("Extracted data:", data)
#             print("Valid JSON")
#         except json.JSONDecodeError as e:
#             print("Invalid JSON!", e)
            
#         save_extracted_resume_info(user_id, data)

#         # 4. Save the extracted data to UserDetails
#         return build_response(
#             message="Resume extracted and saved successfully",
#             status=True,
#             status_code=200,
#             # response={"extracted_info": extracted},
#             http_status_code=status.HTTP_200_OK
#         )
#         file_path = os.path.join(settings.MEDIA_ROOT, reference)

#         if not os.path.exists(file_path):
#             return build_response(
#                 message="File not found on disk",
#                 status=False,
#                 status_code=404,
#                 http_status_code=status.HTTP_404_NOT_FOUND
#             )

#         return FileResponse(
#             open(file_path, 'rb'),
#             as_attachment=True,
#             filename=cv.resumeName
#         )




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
            UserPreferences.objects.create(
                user_id=request.user,
                job_locations=data.get("job_locations"),
                job_titles=data.get("job_titles"),
                current_salary=data.get("current_salary"),
                expected_salary=data.get("expected_salary"),
                notice_period=data.get("notice_period"),
                ai_prediction=data.get("ai_prediction"),
            )
        except Exception as e:
            return build_response(
                message="Failed to save preferences",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return build_response(
            message="Preferences saved successfully",
            status=True,
            status_code=201,
            http_status_code=status.HTTP_201_CREATED,
        )

    def get(self, request):
        preferences = UserPreferences.objects.get(user_id=request.user)
        if not preferences:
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


class UpdateUserPrefrencesView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def put(self, request):
        data = request.data

        try:
            preferences = UserPreferences.objects.get(user_id=request.user)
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

        # Update UserDetails record
        try:
            details = UserDetails.objects.get(user_id=request.user)
        except UserDetails.DoesNotExist:
            details = UserDetails(user_id=request.user)

        # Now assign all required fields before saving
        details.first_name = data.get("first_name")
        details.last_name = data.get("last_name")
        details.position = data.get("position")
        details.country_code = data.get("country_code")
        details.mobile_number = data.get("mobile_number")
        details.nationality = data.get("nationality")
        details.english_proficiency = data.get("english_proficiency")
        details.arabic_proficiency = data.get("arabic_proficiency")
        details.user_skills = data.get("user_skills")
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
        details = UserDetails.objects.get(user_id=request.user)
        preferences = UserPreferences.objects.get(user_id=request.user)
        if not details or not preferences:
            return build_response(
                message="Form data not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        data = {
            "first_name": details.first_name,
            "last_name": details.last_name,
            "position": details.position,
            "country_code": details.country_code,
            "mobile_number": details.mobile_number,
            "nationality": details.nationality,
            "english_proficiency": details.english_proficiency,
            "arabic_proficiency": details.arabic_proficiency,
            "user_skills": details.user_skills,
            "headline": preferences.headline,
            "summary": preferences.summary,
            "cover_letter": preferences.cover_letter,
            "total_experience:": preferences.total_experience,
        }

        return build_response(
            message="User form retrieved successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


class UserJobsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not isinstance(request.data, list):
            return build_response(
                message="Expected a list of job entries",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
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

            try:
                job = UserJobs.objects.create(
                    user_id=request.user,
                    job_title=item.get("job_title"),
                    company_name=item.get("company_name"),
                    company_url=item.get("company_url"),
                    location=item.get("location"),
                    job_url=item.get("job_url"),
                    work_type=item.get("work_type"),
                    posted_at=item.get("posted_at"),
                    salary=item.get("salary"),
                    description=item.get("description"),
                    status=False,  # always false regardless of input
                    is_easy_apply=item.get("is_easy_apply"),
                )
                saved_jobs.append({"id":job.id, "job_title": job.job_title})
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
    
class GetScrapedJobsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        jobs = UserJobs.objects.filter(user_id=request.user).order_by("-id")
        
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

        if job_id is None or new_status is None:
            return build_response(
                message="Both 'job_id' and 'status' are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        job = UserJobs.objects.get(id=job_id, user_id=request.user)
        if not job:
            return build_response(
                message="Job not found for the current user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )
        job.status = new_status
        job.save()

        return build_response(
            message="Job status updated successfully",
            status=True,
            status_code=200,
            http_status_code=status.HTTP_200_OK
        )
    
class RunScraperView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        flask_url = "http://127.0.0.1:5000/easy-apply"

        payload = {
            "token": request.auth.key,  
            "user_id": request.user.id
        }

        try:
            response = requests.post(flask_url, json=payload)

            if response.status_code == 200:
                return Response({
                    "message": "Scraper triggered successfully",
                    "scraper_response": response.json()
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "message": "Failed to trigger scraper",
                    "status_code": response.status_code,
                    "error": response.text
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        except requests.exceptions.RequestException as e:
            return Response({
                "message": "Connection to scraper failed",
                "error": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
class UserReportsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        report = UserReports.objects.get(user_id=request.user)
        if not report:
            return build_response(
            message="No report found for user",
            status=False,
            status_code=404,
            http_status_code=status.HTTP_404_NOT_FOUND
        )
        report_data = {
            "reporting_frequency": report.reporting_frequency,
            "last_report": report.last_report,
            "delivered_on": report.delivered_on,
            "is_pending": report.is_pending
        }
        return build_response(
            message="Report fetched successfully",
            status=True,
            status_code=200,
            response=report_data,
            http_status_code=status.HTTP_200_OK
        )

    def post(self, request):
        data = request.data
        freq = data.get('reporting_frequency')

        # Enum validation
        if freq not in ReportingFrequency.values:
            return build_response(
                message="Invalid reporting frequency. Choose from daily, weekly, monthly.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        try:
            report, _ = UserReports.objects.get_or_create(user_id=request.user)
            report.reporting_frequency = freq
            report.last_report = None
            report.delivered_on = None
            report.is_pending = True
            report.save()

            return build_response(
                message="Report settings saved successfully",
                status=True,
                status_code=201,
                http_status_code=status.HTTP_201_CREATED
            )
        except Exception as e:
            return build_response(
                message="Failed to save report settings",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
class GenerateReportView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            report_settings = UserReports.objects.get(user_id=request.user)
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

        jobs = UserJobs.objects.filter(user_id=request.user, created_at__gte=start_date)
        total_jobs = jobs.count()

        easy_apply_jobs = jobs.filter(is_easy_apply=True)
        total_easy = easy_apply_jobs.count()

        applied_easy = easy_apply_jobs.filter(status=True).count()

        percent_easy = (total_easy / total_jobs * 100) if total_jobs else 0
        percent_applied = (applied_easy / total_easy * 100) if total_easy else 0

        html = f"""
        <html>
            <head>
                <meta charset="UTF-8">
                <title>Job Application Report</title>
            </head>
            <body style="margin: 0; padding: 0; background-color: #f2f4f8; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
                <div style="max-width: 650px; margin: 40px auto; background: #ffffff; border-radius: 10px; overflow: hidden; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08);">
                    <div style="background-color: #0056b3; color: white; padding: 30px 20px;">
                        <h2 style="margin: 0; font-size: 22px; text-align: center;">📊 Job Application Report ({frequency.capitalize()})</h2>
                    </div>
                    <div style="padding: 30px 40px;">
                        <p style="font-size: 15px; color: #444; text-align: center; margin-bottom: 30px;">
                            <strong>Time Range:</strong><br>
                            <span style="color: #222;">{start_date.strftime('%Y-%m-%d %H:%M')}</span> to
                            <span style="color: #222;">{now.strftime('%Y-%m-%d %H:%M')}</span>
                        </p>

                        <table style="width: 100%; border-collapse: collapse; font-size: 16px;">
                            <thead>
                                <tr style="background-color: #eef2f7;">
                                    <th style="text-align: left; padding: 12px; border-bottom: 2px solid #ccc;">Metric</th>
                                    <th style="text-align: right; padding: 12px; border-bottom: 2px solid #ccc;">Value</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                                    <td style="padding: 12px; border-top: 1px solid #eee;">Total Jobs</td>
                                    <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;">{total_jobs}</td>
                                </tr>
                                <tr>
                                    <td style="padding: 12px; border-top: 1px solid #eee;">Easy Apply Jobs</td>
                                    <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;">
                                        {total_easy} <span style="color: #888;">({percent_easy:.2f}%)</span>
                                    </td>
                                </tr>
                                <tr>
                                    <td style="padding: 12px; border-top: 1px solid #eee;">Applied Easy Apply Jobs</td>
                                    <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;">
                                        {applied_easy} <span style="color: #888;">({percent_applied:.2f}%)</span>
                                    </td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                    <div style="background-color: #f6f8fb; padding: 20px; text-align: center; font-size: 13px; color: #999;">
                        This report was generated automatically by <strong>HireOne</strong>.
                    </div>
                </div>
            </body>
        </html>

        """

        return HttpResponse(html)
        