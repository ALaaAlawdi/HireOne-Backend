from django.contrib.auth.models import User
from django.http import HttpResponse
from django.utils import timezone
from urllib.parse import unquote
import os
import json
import time
import threading
from asgiref.sync import async_to_sync
from rest_framework.views import APIView
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from copy import copy

from apps.core.llms import openai_chat, deepseek_chat
from apps.core.helpers import safe_b64decode, safe_b64encode
from authapp.utils import (
    build_response,
    generate_reference,
    extract_valid_json,
    extract_and_save_resume_info,
    generate_user_preferences,
    automation_pipeline_user,
    decode_url_encoded_data,
    generate_user_text_rag,
)
from authapp.report_service import get_user_preferences_form_html
from apps.linkedin.queries import get_or_create_steel_profile, save_profile_id, get_profile_id
from apps.profiles.models import (
    UserFiles,
    UserPreferences,
    UserDetails,
    UserCommonQuestions,
    UserFilesRag,
)
from apps.jobs.models import UserJobs
from apps.subscriptions.models import UserPlans
from apps.linkedin.models import UserLinkedInAccountCredentials
from apps.adminpanel.permissions import admin_required_class_view
from authapp.knowledge_center.rag import KnowledgeCenter
from authapp.prompts import getAIPredictionPrompt, getPromptAnswerFromCV
from apps.core.logger import setup_logger
from django.conf import settings

logger = setup_logger(__name__)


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
                message=f"Failed to extract or parse resume info: {str(mes)}",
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
            "location": safe_b64decode(details.location) or "Saudi Arabia",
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
            "location": safe_b64decode(details.location) or "Saudi Arabia",
            "country_code": safe_b64decode(details.country_code),
            "mobile_number": safe_b64decode(safe_b64decode(details.mobile_number)),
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
            common_questions, created = UserCommonQuestions.objects.get_or_create(user_id=user_id)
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
                s, message = generate_user_text_rag(user_id)
                if s:
                    userRagfiles = UserFilesRag.objects.filter(user_id=user_id).last()
            except Exception as e:
                logger.error(f"[RAG] Error for user {user_id}: {str(e)}")
                pass
        else:
            logger.info(f"[RAG] RAG already exists for user {user_id}, skipping regeneration.")

        if not userRagfiles:
            return build_response(
                message="Resume data not ready — please upload your CV and try again.",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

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

        if not ai_prediction:
            ai_prediction = "ai"

        common_q = getPromptAnswerFromCV(common_questions=common_questions)

        user_cv_text = None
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

        # Build user profile block from DB so the AI uses real data, not guesses
        profile_lines = []
        try:
            details = UserDetails.objects.filter(user_id=user_id).first()
            if details:
                profile_lines += [
                    f"First name: {safe_b64decode(details.first_name)}",
                    f"Last name: {safe_b64decode(details.last_name)}",
                    f"Job title: {safe_b64decode(details.position)}",
                    f"Location: {safe_b64decode(details.location) or 'Saudi Arabia'}",
                    f"Phone: {safe_b64decode(details.mobile_number)}",
                    f"Country code: {safe_b64decode(details.country_code)}",
                    f"Nationality: {safe_b64decode(details.nationality)}",
                    f"English proficiency: {safe_b64decode(details.english_proficiency)}",
                    f"Arabic proficiency: {safe_b64decode(details.arabic_proficiency)}",
                ]
            prefs = UserPreferences.objects.filter(user_id=user_id).first()
            if prefs:
                profile_lines += [
                    f"Email: {User.objects.get(pk=user_id).email}",
                    f"Headline: {prefs.headline}",
                    f"Summary: {prefs.summary}",
                ]
        except Exception:
            pass
        profile_block = "\n".join(profile_lines)

        # Build the prompt
        prompt = (
            f"{user_cv_text}\n\n"
            f"## User Profile\n{profile_block}\n\n"
            "Remember: answer the question based on the User's real profile data above.\n"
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
                "disability_status",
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
                "disability_status": obj.disability_status,
                "current_salary": obj.current_salary,
                "expected_salary": obj.expected_salary,
                "bachelor_completed": obj.bachelor_completed,
                "english_level": obj.english_level,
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
            return build_response(
                message=f"Exception occurred: {e}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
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
                user=request.user, is_active=True, is_cancelled=False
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
            s, message = generate_user_text_rag(user.id)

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

    # GET -> Return a user's profile_id (using user_id)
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

    # POST -> Save or update profile_id (using user_id)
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


__all__ = [
    "UserResumeView",
    "ExtractAndSaveResumeView",
    "GenerateUserPreferencesView",
    "UserPreferencesView",
    "RenderUserPreferencesForm",
    "UpdateUserPrefrencesView",
    "UpdateUserPrefrencesFromWebView",
    "UpdateUserDetailsView",
    "ChatbotAPIView",
    "UserCommonQuestionsView",
    "UserAccountStatusView",
    "UserRagFilesView",
    "UserSteelProfileView",
]
