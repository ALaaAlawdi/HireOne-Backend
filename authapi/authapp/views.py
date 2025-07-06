from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.http import FileResponse
from django.conf import settings
from rest_framework.authtoken.models import Token
from rest_framework.views import APIView
from rest_framework import status
import requests
import dotenv
import os 
import json 
from .serializers import SignupSerializer
from .utils import build_response, build_prompt_title_jobs, openai_chat , read_pdf ,build_prompt_resume_extraction , save_extracted_resume_info
from .models import UserFiles, UserPreferences
from django.conf import settings
import os
from rest_framework.permissions import IsAuthenticated
from .models import UserFiles, User , UserAccounts , UserPreferences , UserDetails , UserDetailsFormModel , UserExperience, UserFiles ,  UserCertifications ,  UserEducation,  UserJobs,   UserProjects
import logging

# Load environment variables
dotenv.load_dotenv()
from rest_framework.response import Response
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated

from .models import (
    UserAccounts,
    UserFiles,
    UserPreferences,
    UserDetails,
    UserExperience,
    UserProjects,
    UserEducation,
    UserCertifications,
    UserJobs,
)
from .utils import build_response, generate_reference
import os

class UserSignupView(APIView):
    def post(self, request):
        email = request.data.get('email')
        username = request.data.get('username')  
        password = request.data.get('password')

        if not email or not username or not password:
            return build_response(
                message="Missing required fields",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(email=email).exists():
            return build_response(
                message="Email already in use",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(username=username).exists():
            return build_response(
                message="Username already in use",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.create_user(username=username, email=email, password=password)
            token, _ = Token.objects.get_or_create(user=user)

            return build_response(
                message="Signup successful",
                status=True,
                status_code=201,
                response={"token": token.key},
                http_status_code=status.HTTP_201_CREATED
            )

        except Exception as e:
            return build_response(
                message="Signup failed",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class UserLoginView(APIView):
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return build_response(
                message="Invalid email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )

        user = authenticate(username=user.username, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return build_response(
                message="Login successful",
                status=True,
                status_code=200,
                response={"token": token.key},
                http_status_code=status.HTTP_200_OK
            )
        return build_response(
            message="Incorrect password",
            status=False,
            status_code=400,
            http_status_code=status.HTTP_400_BAD_REQUEST
        )

class UserResumeView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        uploaded_file = request.FILES.get('file')
        if not uploaded_file:
            return build_response(
                message="No file provided",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        user = request.user
        upload_dir = os.path.join(settings.MEDIA_ROOT, "resumes")
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, uploaded_file.name)

        with open(file_path, 'wb+') as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)

        # Save file info to the database
        user_file = UserFiles.objects.create(
            user_id=user,
            resumePath=file_path,
            resumeName=uploaded_file.name
        )

        return build_response(
            message="File uploaded and saved successfully",
            status=True,
            status_code=201,
            response={
                "resumeName": user_file.resumeName,
                "resumePath": user_file.resumePath
            },
            http_status_code=status.HTTP_201_CREATED
        )

# we post file and read it using read_pdf from utils 
class UploadResumeView(APIView):
    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return build_response(
                message="No file provided",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        text = read_pdf(file)
        if not text:
            return build_response(
                message="Error reading PDF",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # Save file info to the database
        user = request.user if request.user.is_authenticated else None
        user_file = None
        if user:
            user_file = UserFiles.objects.create(
                user_id=user,
                resumePath=file.name,  # You may want to save the actual path if you save the file
                resumeName=file.name
            )
        return build_response(
            message="PDF read successfully",
            status=True,
            status_code=200,
            response={
                "text": text,
                "resumeName": user_file.resumeName if user_file else file.name,
                "resumePath": user_file.resumePath if user_file else file.name,
                
            },
            http_status_code=status.HTTP_200_OK
        )


# EXTRACT RESUME ACCEPT TEXT 
class ExtractResumeView(APIView):
    def post(self, request):
        text = request.data.get('resume_text')
        if not text:
            return build_response(
                message="No text provided",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        # Here you would implement your logic to extract relevant information from the resume text
        extracted_info = build_prompt_resume_extraction(text)
        if not extracted_info:
            return build_response(
                message="Error extracting resume information",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        extracted_info_result = openai_chat(extracted_info)
        if not extracted_info_result:
            return build_response(
                message="open ai error",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )
        return build_response(
            message="Resume extracted successfully",
            status=True,
            status_code=200,
            response={"extracted_info": extracted_info_result},
            http_status_code=status.HTTP_200_OK
        )

# This view generates job titles based on user profile information
class GenerateJobTitlesView(APIView):
    def post(self, request):
        summary = request.data.get('summary')
        skills = request.data.get('skills')
        experience = request.data.get('experience')
        projects = request.data.get('projects')

        if not all([summary, skills, experience, projects]):
            return build_response(
                message="All fields are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        prompt = build_prompt_title_jobs(summary, skills, experience, projects)
        try:
            job_titles = openai_chat(prompt)

        except Exception as e:
            return build_response(
                message=f"Error generating job titles: {str(e)}",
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


    
# input list jobs 
class JobSearchView(APIView):
    def post(self, request):
        job_titles = request.data.get('job_titles', [])
        location = request.data.get('location', '')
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

        return build_response(
            message="Job search completed",
            status=True,
            status_code=200,
            response={"results": results},
            http_status_code=status.HTTP_200_OK
        )


class ExtractAndSaveResumeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user_id = request.data.get('user_id')
        if not user_id:
            return build_response(
                message="user_id is required",
        reference = generate_reference(request.user.id, uploaded_file)
        if not reference:
            return build_response(
                message="Failed to generate reference",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        try:
            existing_cv = UserFiles.objects.filter(user_id=request.user).first()
            if existing_cv:
                # Delete old file from disk
                old_path = os.path.join(settings.MEDIA_ROOT, existing_cv.resumePath)
                if os.path.exists(old_path):
                    os.remove(old_path)
                # Overwrite existing file
                existing_cv.resumePath = reference
                existing_cv.resumeName = uploaded_file.name
                existing_cv.save()
            else:
                # No existing CV, create new
                UserFiles.objects.create(
                    user_id=request.user,
                    resumePath=reference,
                    resumeName=uploaded_file.name
                )

        except Exception as e:
            return build_response(
                message="Failed to save or overwrite CV",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return build_response(
            message="CV uploaded successfully",
            status=True,
            status_code=201,
            response={"reference": reference},
            http_status_code=status.HTTP_201_CREATED
        )

    
class RetrieveCVView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        reference = request.data.get('reference')
        if not reference:
            return build_response(
                message="Missing reference",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        # 1. Get the latest UserFiles record for the user
        try:
            user_file = UserFiles.objects.filter(user_id=user_id).latest('id')
        except UserFiles.DoesNotExist:
            return build_response(
                message="No resume file found for this user",
    def get(self, request):
        try:
            cv = UserFiles.objects.get(user_id=request.user)
        except UserFiles.DoesNotExist:
            return build_response(
                message="No resume found for this user",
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

        try:
            data = json.loads(openai_response)
            print("Extracted data:", data)
            print("Valid JSON")
        except json.JSONDecodeError as e:
            print("Invalid JSON!", e)
            
        save_extracted_resume_info(user_id, data)

        # 4. Save the extracted data to UserDetails
        return build_response(
            message="Resume extracted and saved successfully",
            status=True,
            status_code=200,
            # response={"extracted_info": extracted},
            http_status_code=status.HTTP_200_OK
        )
        file_path = os.path.join(settings.MEDIA_ROOT, reference)

        if not os.path.exists(file_path):
        except UserFiles.MultipleObjectsReturned:
            return build_response(
                message="Multiple resumes found. Only one expected.",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return build_response(
            message="Resume retrieved successfully",
            status=True,
            status_code=200,
            response={
                "resume_name": cv.resumeName,
                "resume_reference": cv.resumePath
            },
            http_status_code=status.HTTP_200_OK
        )
    
class SaveUserPreferencesView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data

        try:
            UserPreferences.objects.create(
                user_id=request.user,
                job_locations=data.get('job_locations'),
                job_titles=data.get('job_titles'),
                current_salary=data.get('current_salary'),
                expected_salary=data.get('expected_salary'),
                notice_period=data.get('notice_period'),
                ai_prediction=data.get('ai_prediction'),
            )
        except Exception as e:
            return build_response(
                message="Failed to save preferences",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return build_response(
            message="Preferences saved successfully",
            status=True,
            status_code=201,
            http_status_code=status.HTTP_201_CREATED
        )
    
class SaveUserFormView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data

        try:
            form_instance = UserDetailsFormModel.objects.create(
                user=request.user,
                first_name=data.get('first_name'),
                last_name=data.get('last_name'),
                position=data.get('position'),
                country_code=data.get('country_code'),
                mobile_number=data.get('mobile_number'),
                location=data.get('location'),
                english_proficiency=data.get('english_proficiency'),
                arabic_proficiency=data.get('arabic_proficiency'),
                headline=data.get('headline'),
                summary=data.get('summary'),
                cover_letter=data.get('cover_letter'),
                total_experience=data.get('years_of_experience')
            )
        except Exception as e:
            return build_response(
                message="Failed to save form",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return build_response(
            message="Form submitted successfully",
            status=True,
            status_code=201,
            response={"id": form_instance.id},
            http_status_code=status.HTTP_201_CREATED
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
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        saved_jobs = []

        for item in request.data:
            try:
                job = UserJobs.objects.create(
                    user_id=request.user,
                    job_title=item.get('job_title'),
                    company_name=item.get('company_name'),
                    company_url=item.get('company_url'),
                    location=item.get('location'),
                    job_url=item.get('job_url'),
                    work_type=item.get('work_type'),
                    posted_at=item.get('posted_at'),
                    salary=item.get('salary'),
                    description=item.get('description'),
                    status=False  # always false regardless of input
                )
                saved_jobs.append({"id": job.id, "job_title": job.job_title})
            except Exception as e:
                return build_response(
                    message="Failed to save one or more jobs",
                    status=False,
                    status_code=500,
                    response={"error": str(e)},
                    http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

        return build_response(
            message="Jobs saved successfully",
            status=True,
            status_code=201,
            response={"jobs": saved_jobs},
            http_status_code=status.HTTP_201_CREATED
        )

    def get(self, request):
        jobs = UserJobs.objects.filter(user_id=request.user).order_by('-id')

        job_list = []
        for job in jobs:
            job_list.append({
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
            })

        return build_response(
            message="Jobs retrieved successfully",
            status=True,
            status_code=200,
            response={"jobs": job_list},
            http_status_code=status.HTTP_200_OK
        )

