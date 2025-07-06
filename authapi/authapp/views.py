from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.http import FileResponse
from django.conf import settings
from rest_framework.authtoken.models import Token
from rest_framework.views import APIView
from rest_framework import status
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

