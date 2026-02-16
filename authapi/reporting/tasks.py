"""Reporting Celery tasks under the reporting app boundary."""

import os
from datetime import timedelta

import requests
from celery import shared_task
from django.contrib.auth.models import User
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from django.utils.html import strip_tags

from authapp.logger import setup_logger
from authapp.models import UserReports

logger = setup_logger(__name__)


def _should_mark_report_pending(reporting_frequency, delivered_on, current_time):
    """Determine whether a report should be marked pending based on frequency."""
    if not delivered_on:
        return True

    time_diff = current_time - delivered_on
    if reporting_frequency == "daily":
        return time_diff >= timedelta(days=1)
    if reporting_frequency == "weekly":
        return time_diff >= timedelta(weeks=1)
    if reporting_frequency == "monthly":
        return time_diff >= timedelta(days=30)
    return False


def _build_report_url(user_id):
    base_url = os.getenv("Generate_REPORT")
    if not base_url:
        return None
    return f"{base_url}{user_id}"


@shared_task
def report_frequency():
    """Check report frequency for each user and send report emails if pending."""
    current_time = timezone.now()
    users = User.objects.all()

    for user in users:
        user_report = UserReports.objects.filter(user_id=user).first()
        if not user_report:
            continue

        user_report.is_pending = _should_mark_report_pending(
            user_report.reporting_frequency,
            user_report.delivered_on,
            current_time,
        )
        user_report.save()

        if not user_report.is_pending:
            continue

        api_url = _build_report_url(user.id)
        if not api_url:
            logger.error("Generate_REPORT env var is not set", extra={"user_id": user.id})
            continue

        try:
            response = requests.get(api_url, timeout=30)
        except requests.RequestException as e:
            logger.error(
                "Failed to call report generation endpoint",
                extra={"user_id": user.id, "error": str(e)},
            )
            continue

        if response.status_code != 200:
            logger.error(
                "Failed to generate report for user",
                extra={"user_id": user.id, "status_code": response.status_code},
            )
            continue

        html_content = response.text
        text_content = strip_tags(html_content)
        email_message = EmailMultiAlternatives(
            subject=f"HireOne {user_report.reporting_frequency} Report {user_report.report_type}",
            body=text_content,
            from_email=os.getenv("EMAIL_HOST_USER"),
            to=[user.email],
        )
        email_message.attach_alternative(html_content, "text/html")
        result = email_message.send(fail_silently=False)
        logger.info(f"Email send result: {result}")

        user_report.delivered_on = current_time
        user_report.is_pending = False
        user_report.save()
        logger.info(f"Report sent to {user.email}")


@shared_task
def change_report_frequency():
    """Update is_pending based on report frequency without sending emails."""
    current_time = timezone.now()
    users = User.objects.all()

    for user in users:
        user_report = UserReports.objects.filter(user_id=user).first()
        if not user_report:
            continue

        user_report.is_pending = _should_mark_report_pending(
            user_report.reporting_frequency,
            user_report.delivered_on,
            current_time,
        )
        user_report.save()
