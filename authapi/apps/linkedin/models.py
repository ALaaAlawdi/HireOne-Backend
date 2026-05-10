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


class SmoothAccount(models.Model):
    """
    Stores the per-user Smooth.sh credentials provisioned at signup.
    smooth_email    — the cPanel email created for this user on smooth.sh
    smooth_password — password for that email account
    smooth_api_key  — Smooth.sh API key, obtained via smooth_scraper.run_for_user()
    """
    user                = models.OneToOneField(User, on_delete=models.CASCADE, related_name='smooth_account')
    smooth_email        = models.EmailField(unique=True)
    smooth_password     = models.CharField(max_length=255)
    smooth_api_key      = models.CharField(max_length=500, blank=True, default='')
    is_linkedin_active  = models.BooleanField(default=False)
    created_at          = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'authapp_smoothaccount'

    def __str__(self):
        return f"{self.user.email} → {self.smooth_email}"
