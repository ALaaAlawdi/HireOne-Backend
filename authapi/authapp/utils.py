from rest_framework.response import Response
from rest_framework import status as http_status
from django.conf import settings
from django.utils import timezone
from django.template.loader import render_to_string
from datetime import timedelta
from .models import UserReports, UserJobs
import os
import uuid


def build_response(
    message="No message found",
    status=False,
    status_code=500,
    response=None,
    http_status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
):
    return Response(
        {
            "message": message,
            "status": status,
            "status_code": status_code,
            "response": response,
        },
        status=http_status_code,
    )


def generate_reference(user_id, uploaded_file):
    if not user_id or not uploaded_file:
        return None

    user_folder_name = f"user_{user_id}"
    folder_path = os.path.join(settings.MEDIA_ROOT, user_folder_name)
    os.makedirs(folder_path, exist_ok=True)

    file_name = f"cv_{uuid.uuid4()}.pdf"
    file_path = os.path.join(folder_path, file_name)

    # Write file to disk
    with open(file_path, "wb+") as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)

    return os.path.join(user_folder_name, file_name)  # relative path for reference
