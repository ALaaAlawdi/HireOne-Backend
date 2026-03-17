from django.db import models
from django.contrib.auth.models import User


class ReportingFrequency(models.TextChoices):
    DAILY = 'daily', 'Daily'
    WEEKLY = 'weekly', 'Weekly'
    MONTHLY = 'monthly', 'Monthly'


class ReportType(models.TextChoices):
    SHORT = "short", "Short"
    FULL = "full", "Full"


class UserReports(models.Model):
    user_id = models.OneToOneField(User, on_delete=models.CASCADE)
    reporting_frequency = models.CharField(
        max_length=255,
        choices=ReportingFrequency.choices,
        default=ReportingFrequency.WEEKLY,
    )
    report_type = models.CharField(
        max_length=10, choices=ReportType.choices, default=ReportType.SHORT
    )
    last_report = models.TextField(null=True, blank=True, default=None)
    delivered_on = models.DateTimeField(null=True, blank=True, default=None)
    is_pending = models.BooleanField(default=True)

    class Meta:
        db_table = 'authapp_userreports'
