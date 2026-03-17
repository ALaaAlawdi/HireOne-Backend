from django.db import models
from django.contrib.auth.models import User


class UserLinkedInAccountCredentials(models.Model):
    user_id = models.OneToOneField(User, on_delete=models.CASCADE)
    linkedin_email = models.CharField(max_length=255)
    linkedin_password = models.CharField(max_length=255)
    is_authorized = models.BooleanField(default=False)

    class Meta:
        db_table = 'authapp_userlinkedinaccountcredentials'


class SteelProfile(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="steel_profiles")
    profile_id = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'authapp_steelprofile'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.email} → {self.profile_id}"


class UserScraperLogs(models.Model):
    user_linkedin_account = models.ForeignKey(
        UserLinkedInAccountCredentials, on_delete=models.CASCADE
    )
    scraper_logs = models.JSONField(null=True, blank=True, default=None)
    number_of_retries = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(null=True, blank=True, default=None)

    class Meta:
        db_table = 'authapp_userscraperlogs'
