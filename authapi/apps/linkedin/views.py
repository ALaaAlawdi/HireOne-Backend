from django.contrib.auth.models import User
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from urllib.parse import unquote
import base64
from rest_framework.response import Response
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated

from apps.core.helpers import safe_b64decode, safe_b64encode
from authapp.utils import build_response
from apps.linkedin.models import UserLinkedInAccountCredentials
from apps.profiles.models import UserFiles
from authapp.verify_linkedin_credentials import test_linkedin_credentials
from apps.core.logger import setup_logger

logger = setup_logger(__name__)


@api_view(["POST"])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def smooth_apply_view(request):
    """
    POST /api/smooth/apply/

    Queues a background Celery task that applies to all pending external
    (non-Easy-Apply) jobs for the authenticated user using their Smooth API key.

    Returns HTTP 202 immediately — the actual work happens asynchronously.
    """
    from authapp.tasks import run_smooth_apply_for_user

    user_id = request.user.pk
    run_smooth_apply_for_user.delay(user_id)
    logger.info("Smooth apply queued", extra={"user_id": user_id})
    return Response(
        {"status": "queued", "message": "External job applications queued for processing."},
        status=status.HTTP_202_ACCEPTED,
    )


class UserLinkedInAccountView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from apps.linkedin.models import SmoothAccount

        # If credentials already exist and are authorized, return early.
        existing = UserLinkedInAccountCredentials.objects.filter(user_id=request.user).first()
        if existing and existing.linkedin_email and existing.linkedin_password and existing.is_authorized:
            return build_response(
                message="LinkedIn already connected",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )

        # Use credentials from request body if provided, otherwise fall back to SmoothAccount.
        email    = request.data.get("email")
        password = request.data.get("password")

        if not email or not password:
            smooth = SmoothAccount.objects.filter(user=request.user).first()
            if not smooth or not smooth.smooth_email:
                from authapp.tasks import provision_smooth_account
                provision_smooth_account.delay(request.user.pk)
                return build_response(
                    message="Your account is being set up. Please wait a moment and try again.",
                    status=False,
                    status_code=202,
                    http_status_code=status.HTTP_202_ACCEPTED,
                )
            email    = smooth.smooth_email
            password = smooth.smooth_password

        try:
            if test_linkedin_credentials(email, password, request.user.id):
                account, _ = UserLinkedInAccountCredentials.objects.get_or_create(
                    user_id=request.user
                )
                account.linkedin_email    = safe_b64encode(email)
                account.linkedin_password = safe_b64encode(password)
                account.is_authorized     = True
                account.save()

                return build_response(
                    message="LinkedIn connected successfully",
                    status=True,
                    status_code=201,
                    http_status_code=status.HTTP_201_CREATED,
                )
            else:
                return build_response(
                    message="LinkedIn login failed — credentials incorrect or account not found",
                    status=False,
                    status_code=500,
                    http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        except Exception as e:
            return build_response(
                message="Failed to connect LinkedIn",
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


__all__ = [
    "UserLinkedInAccountView",
    "ScraperViewToGetLinkedInAccountCredentials",
    "ScraperViewToGetUserResume",
]
