from django.contrib.auth.models import User
from django.http import HttpResponse
from django.utils import timezone
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework import status
import json
import traceback
from django.core.paginator import Paginator
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q, Sum
from django.utils.timezone import now
from sympy.ntheory import qs

from authapp.utils import build_response
from apps.profiles.models import UserPreferences, LocationFilterChoices
from apps.jobs.models import UserJobs, JobStatus
from apps.subscriptions.models import UserPlans
from apps.reports.models import UserReports, ReportingFrequency, ReportType
from authapp.report_service import prepare_job_report_data, generate_report_html
from apps.adminpanel.permissions import admin_required_class_view
from apps.core.logger import setup_logger

logger = setup_logger(__name__)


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

    
class UserAnalayticsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            user = request.user
            period = str(request.data.get("period", "all")).lower()
            page = int(request.data.get("page", 1))
            page_size = int(request.data.get("page_size", 10))
            filter_jobs = str(request.data.get("filter_jobs", "total_jobs"))

            if period not in {"all", "daily", "weekly", "monthly"}:
                return build_response(
                    message="Invalid period. Use: all, daily, weekly, monthly.",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            # get user preferences
            user_prefs = UserPreferences.objects.filter(user_id=user.id).first()

            filter_location = (
                user_prefs.location_filter
                if user_prefs and user_prefs.location_filter
                else "all"
            )

            qs = UserJobs.objects.filter(user_id=user.id)

            # location filter
            if filter_location == LocationFilterChoices.SELECTED.value:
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

            now_dt = timezone.now()

            if period == "daily":
                qs = qs.filter(updated_at__gte=now_dt - timedelta(hours=24))
            elif period == "weekly":
                qs = qs.filter(updated_at__gte=now_dt - timedelta(days=7))
            elif period == "monthly":
                qs = qs.filter(updated_at__gte=now_dt - timedelta(days=30))

            # period-based counts
            total_jobs = qs.count()
            easy_apply_qs = qs.filter(is_easy_apply=True)
            direct_qs = qs.filter(is_easy_apply=False)

            easy_total = easy_apply_qs.count()
            direct_total = direct_qs.count()

            in_progress_qs = qs.filter(status__in=[JobStatus.IN_PROGRESS, JobStatus.DIRECT_APPLY])
            submitted_qs = qs.filter(status=JobStatus.APPLIED)
            failed_qs = qs.filter(status=JobStatus.Retry_Scheduled)

            # period stats
            submitted_easy = easy_apply_qs.filter(status=JobStatus.APPLIED).count()
            submitted_external = direct_qs.filter(status=JobStatus.APPLIED).count()
            submitted = submitted_easy + submitted_external

            in_progress_easy = easy_apply_qs.filter(status=JobStatus.IN_PROGRESS).count()
            in_progress_external = direct_qs.filter(status=JobStatus.DIRECT_APPLY).count()
            in_progress = in_progress_easy + in_progress_external

            failed_easy = easy_apply_qs.filter(status=JobStatus.Retry_Scheduled).count()
            failed_external = direct_qs.filter(status=JobStatus.Retry_Scheduled).count()
            failed = failed_easy + failed_external

            # filtering list
            if filter_jobs == "total_jobs":
                filtered_qs = qs
            elif filter_jobs == "easy_apply":
                filtered_qs = easy_apply_qs
            elif filter_jobs == "external_apply":
                filtered_qs = direct_qs
            elif filter_jobs == "submitted":
                filtered_qs = submitted_qs
            elif filter_jobs == "in_progress":
                filtered_qs = in_progress_qs
            elif filter_jobs == "Retry Scheduled":
                filtered_qs = failed_qs
            else:
                filtered_qs = qs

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
                    return {
                        'items': [],
                        'total_count': 0,
                        'total_pages': 0,
                        'current_page': 1,
                        'has_next': False,
                        'has_previous': False,
                    }

            selected_list_paginated = paginate_queryset(filtered_qs, page, page_size)

            # ✅ FINAL RESPONSE FIX
            data = {
                "total_jobs": total_jobs,
                "direct_jobs": direct_total,
                "easy_applied": {
                    "total": easy_total,
                    "successful": submitted,
                    "in_progress": in_progress,
                    "failed": failed,
                },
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


__all__ = [
    "UserReportsView",
    "GenerateReportView",
    "UserAnalayticsView",
    "UserStatsView",
]
