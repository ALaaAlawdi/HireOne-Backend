from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework import status
import requests
import os
import json
import re
from django.core.paginator import Paginator
from rest_framework.response import Response
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q

from authapp.utils import build_response
from apps.profiles.models import UserFiles, UserPreferences, UserDetails
from apps.jobs.models import UserJobs, AdditionalData, JobStatus
from apps.linkedin.models import UserLinkedInAccountCredentials, UserScraperLogs
from authapp.report_service import send_login_error_email
from apps.core.logger import setup_logger

logger = setup_logger(__name__)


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
            if item.get("is_easy_apply") is None:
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
                    apply_url=item.get("apply_url"),
                    description=item.get("description"),
                    is_easy_apply=item.get("is_easy_apply"),
                )
                # if not job.is_easy_apply:
                #     job.status = JobStatus.DIRECT_APPLY
                # else:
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
        page = int(request.GET.get("page", 1))
        page_size = int(request.GET.get("page_size", 5))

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
                logger.info(f"Starting job for user Attempt #{i+1}...")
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
                        logger.info(f"Finished job with no errors")
                        return

                elif data:
                    status_val = data["status"]
                    error = data["error"]
                    is_system_failure = data["is_system_failure"]
                    error_logs.append(
                        {
                            f"error_at_attempt_{i+1}": error,
                            "status": status_val,
                            "is_system_failure": is_system_failure,
                        }
                    )

                    if not email_sent and is_system_failure is False:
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
            scraper_logs=[],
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


class UserScraperLogsView(APIView):
    def get(self, request):
        try:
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


class JobsLogs(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        job_id = request.data.get("job_id")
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
            logs = AdditionalData.objects.filter(user_id=user.id, job_id=job_id)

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


__all__ = [
    "UserJobsView",
    "GetUSerJobsForWebView",
    "RunScraperView",
    "UserScraperLogsView",
    "JobsLogs",
]
