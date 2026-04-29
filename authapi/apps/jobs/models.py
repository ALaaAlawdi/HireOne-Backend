from django.db import models
from django.contrib.auth.models import User


class JobStatus(models.TextChoices):
    NOT_APPLIED = "not applied", "Not Applied"
    IN_PROGRESS = "in_progress", "In Progress"
    APPLIED = "applied", "Applied"
    DIRECT_APPLY = "direct apply", "Direct Apply"
    Retry_Scheduled = "retry scheduled", "Retry Scheduled"


class UserJobs(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    job_title = models.TextField(blank=True, default="")
    company_name = models.TextField(blank=True, default="")
    company_url = models.TextField(blank=True, default="")
    location = models.TextField(blank=True, default="")
    job_url = models.TextField()
    work_type = models.TextField(blank=True, default="")
    posted_at = models.TextField(blank=True, default="")
    posted_raw = models.TextField(blank=True, default="")
    salary = models.TextField(blank=True, default="")
    description = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20, choices=JobStatus.choices, default=JobStatus.NOT_APPLIED
    )
    apply_url = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_easy_apply = models.BooleanField()

    class Meta:
        db_table = 'authapp_userjobs'


class AdditionalData(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE, blank=False)
    job = models.ForeignKey(UserJobs, on_delete=models.CASCADE, default=None)
    data_and_label = models.JSONField()

    class Meta:
        db_table = 'authapp_additionaldata'


class UserApplyTurn(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="apply_turn")
    remaining_turns = models.IntegerField(default=2)
    last_reset = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'authapp_userapplyturn'

    def __str__(self):
        return f"{self.user.username} - {self.remaining_turns} turns left"
