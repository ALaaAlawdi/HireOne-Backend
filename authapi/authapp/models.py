import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from enum import Enum


class PlanNames(Enum):
    BASIC = 'Basic'
    STANDARD = 'Standard'
    PREMIUM = 'Premium'
    
class LocationFilterChoices(models.TextChoices):
    ALL = "all", "All Locations"
    SELECTED = "selected", "Selected Locations"


class DurationChoices(models.TextChoices):
    DAILY = '1D', '1 Day'
    MONTHLY = '1M', '1 Month'

ANSWER_MODE = (
        ("ai", "AI"),
        ("semi", "Semi"),
    )
YES_NO_DEPENDS = (
        ("yes", "Yes"),
        ("no", "No"),
        ("depends", "Depends"),
    )
YES_NO = (
        ("yes", "Yes"),
        ("no", "No"),
    )

class Plans(models.Model):
    name = models.TextField(max_length=100, default=PlanNames.BASIC.value)
    description = models.TextField()
    price = models.DecimalField(max_digits=8 , decimal_places=2)
    duration = models.CharField(max_length=20 , choices=DurationChoices.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
class UserPlans(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    plan = models.ForeignKey(Plans,on_delete=models.CASCADE)
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    is_cancelled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class UserLinkedInAccountCredentials(models.Model):
    user_id = models.OneToOneField(User, on_delete=models.CASCADE)
    linkedin_email = models.CharField(max_length=255)
    linkedin_password = models.CharField(max_length=255)
    is_authorized = models.BooleanField(default=False)

class UserFiles(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE, blank=False)
    resumePath = models.CharField(max_length=255, null=False, blank=False)
    resumeName = models.CharField(max_length=255)

class UserPreferences(models.Model):
    user_id = models.OneToOneField(User, on_delete=models.CASCADE)
    job_locations = models.JSONField()
    job_titles = models.JSONField()
    headline = models.TextField(null=True, blank=True)
    cover_letter = models.TextField(null=True, blank=True)
    summary = models.TextField(null=True, blank=True)
    location_filter = models.CharField(max_length=20 , choices=LocationFilterChoices.choices , default=LocationFilterChoices.SELECTED)


class UserDetails(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    first_name = models.CharField(max_length=255, null=True, blank=True)
    last_name = models.CharField(max_length=255, null=True, blank=True)
    position = models.CharField(max_length=255, null=True, blank=True)
    country_code = models.CharField(max_length=255)
    mobile_number = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    nationality = models.CharField(max_length=255, null=True, blank=True)
    english_proficiency = models.CharField(max_length=255, null=True, blank=True)
    arabic_proficiency = models.CharField(max_length=255, null=True, blank=True)
    user_skills = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    

class UserExperience(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    company = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

class UserProjects(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=500)
    description = models.CharField(max_length=1000, null=True, blank=True)
    link = models.CharField(max_length=500, null=True, blank=True)
    start_date = models.CharField(max_length=255, null=True, blank=True)
    end_date = models.CharField(max_length=255, null=True, blank=True)

class UserEducation(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    institute = models.CharField(max_length=255)
    major = models.CharField(max_length=255)
    start_date = models.CharField(max_length=255, null=True, blank=True)
    end_date = models.CharField(max_length=255, null=True, blank=True)
    grade = models.CharField(max_length=255, null=True, blank=True)

class UserCertifications(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    ceritification_name = models.CharField(max_length=255)
    certification_link = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)

class JobStatus(models.TextChoices):
    NOT_APPLIED = "not applied", "Not Applied"
    IN_PROGRESS = "in_progress", "In Progress"
    APPLIED = "applied", "Applied"
    DIRECT_APPLY = "direct apply", "Direct Apply"
    Retry_Scheduled = "retry scheduled", "Retry Scheduled"

class UserJobs(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE)
    job_title = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255)
    company_url = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    job_url = models.CharField(max_length=255)
    work_type = models.CharField(max_length=255)
    posted_at = models.CharField(max_length=255)
    salary = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=JobStatus.choices, default=JobStatus.NOT_APPLIED,)
    apply_url = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_easy_apply = models.BooleanField()

class ReportingFrequency(models.TextChoices):
    DAILY = 'daily', 'Daily'
    WEEKLY = 'weekly', 'Weekly'
    MONTHLY = 'monthly', 'Monthly'

class ReportType(models.TextChoices):
    SHORT = "short", "Short"
    FULL = "full", "Full"

class UserReports(models.Model):
    user_id = models.OneToOneField(User, on_delete=models.CASCADE)
    reporting_frequency = models.CharField(max_length=255, choices=ReportingFrequency.choices , default=ReportingFrequency.WEEKLY)
    report_type = models.CharField(max_length=10, choices=ReportType.choices, default=ReportType.SHORT)  # new field
    last_report = models.TextField(null=True, blank=True, default=None)
    delivered_on = models.DateTimeField(null=True, blank=True, default=None)
    is_pending = models.BooleanField(default=True)

class UserScraperLogs(models.Model):
    user_linkedin_account = models.ForeignKey(UserLinkedInAccountCredentials, on_delete=models.CASCADE, null=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    scraper_logs = models.JSONField(null=True, blank=True, default=None)
    number_of_retries = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(null=True, blank=True, default=None)

class AdditionalData(models.Model):
    user_id = models.ForeignKey(User, on_delete=models.CASCADE, blank=False)
    job = models.ForeignKey(UserJobs, on_delete=models.CASCADE, default=None)
    data_and_label = models.JSONField()


class UserCommonQuestions(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="common_questions")
    answer_mode = models.CharField(max_length=10, choices=ANSWER_MODE, default="ai")

    # “semi” fields (nullable so AI mode doesn't require them)
    relocate = models.CharField(max_length=10, choices=YES_NO_DEPENDS, null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)  # Notice period / joining date
    current_salary = models.CharField(max_length=50, null=True, blank=True)
    expected_salary = models.CharField(max_length=50, null=True, blank=True)
    bachelor_completed = models.CharField(max_length=3, choices=YES_NO, null=True, blank=True)
    english_level = models.CharField(max_length=20, null=True, blank=True)  # e.g., Beginner, Intermediate, Fluent
    disability_status = models.CharField(max_length=3, choices=YES_NO, null=True, blank=True)
    experience_count = models.CharField(max_length=50 , null=True , blank=True)

    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
 
class UserApplyTurn(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="apply_turn")
    remaining_turns = models.IntegerField(default=2)
    last_reset = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.remaining_turns} turns left"
    

class GoogleAccount(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="google_account")
    access_token = models.CharField(max_length=512)
    refresh_token = models.CharField(max_length=512, blank=True, null=True)
    token_expiry = models.DateTimeField(blank=True, null=True)
    scope = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"GoogleAccount(user={self.user.email})"
    

class UserFilesRag(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rag_files")
    file_name = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    
    uploaded_at = models.DateTimeField(auto_now_add=True)

class SteelProfile(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="steel_profiles")
    profile_id = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']  # newest first

    def __str__(self):
        return f"{self.user.email} → {self.profile_id}"


# ────────────────────────────────────────────────────────────────
# STRIPE PAYMENT MODELS
# ────────────────────────────────────────────────────────────────


class StripeCustomer(models.Model):
    """Store Stripe customer IDs for users"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="stripe_customer")
    stripe_customer_id = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.email} → {self.stripe_customer_id}"


class StripePlan(models.Model):
    """Connect Plans to Stripe Product and Price IDs"""
    plan = models.OneToOneField(Plans, on_delete=models.CASCADE, related_name="stripe_plan")
    stripe_product_id = models.CharField(max_length=255)
    stripe_price_id = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.plan.name} → {self.stripe_product_id}"


class StripePaymentIntent(models.Model):
    """Track Stripe payment intents"""
    STATUS_CHOICES = (
        ('requires_payment_method', 'Requires Payment Method'),
        ('requires_confirmation', 'Requires Confirmation'),
        ('requires_action', 'Requires Action'),
        ('processing', 'Processing'),
        ('requires_capture', 'Requires Capture'),
        ('canceled', 'Canceled'),
        ('succeeded', 'Succeeded'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="stripe_payments")
    user_plan = models.ForeignKey(UserPlans, on_delete=models.SET_NULL, null=True, blank=True)
    stripe_payment_intent_id = models.CharField(max_length=255, unique=True)
    stripe_client_secret = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # in cents
    currency = models.CharField(max_length=3, default='USD')
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='requires_payment_method')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.email} - {self.stripe_payment_intent_id} ({self.status})"


class StripeWebhookEvent(models.Model):
    """Store Stripe webhook events for debugging"""
    stripe_event_id = models.CharField(max_length=255, unique=True)
    event_type = models.CharField(max_length=100)
    payload = models.JSONField()
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.event_type} - {self.stripe_event_id}"


# ────────────────────────────────────────────────────────────────
# ADMIN MANAGEMENT MODELS (Phase 1)
# ────────────────────────────────────────────────────────────────


class AdminRole(models.TextChoices):
    """Admin role levels"""
    SUPER_ADMIN = "super_admin", "Super Admin"  # Full access
    ADMIN = "admin", "Admin"  # Most features
    MODERATOR = "moderator", "Moderator"  # Limited features


class AdminUser(models.Model):
    """Extended admin information for users"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="admin_profile")
    role = models.CharField(max_length=50, choices=AdminRole.choices, default=AdminRole.ADMIN)
    is_active = models.BooleanField(default=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    last_ip_address = models.CharField(max_length=45, null=True, blank=True)  # IPv6 compatible
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.email} ({self.role})"

    def has_permission(self, permission: str) -> bool:
        """Check if admin has specific permission"""
        if self.role == AdminRole.SUPER_ADMIN:
            return True
        
        admin_permissions = {
            AdminRole.ADMIN: [
                'manage_users',
                'manage_plans',
                'view_stats',
                'view_reports',
                'manage_subscriptions',
            ],
            AdminRole.MODERATOR: [
                'view_stats',
                'view_reports',
            ],
        }
        return permission in admin_permissions.get(self.role, [])


class AdminAuditLog(models.Model):
    """Audit trail for all admin actions"""
    ACTION_CHOICES = (
        ('login', 'Admin Login'),
        ('logout', 'Admin Logout'),
        ('user_create', 'User Created'),
        ('user_update', 'User Updated'),
        ('user_delete', 'User Deleted'),
        ('plan_create', 'Plan Created'),
        ('plan_update', 'Plan Updated'),
        ('plan_delete', 'Plan Deleted'),
        ('subscription_update', 'Subscription Updated'),
        ('subscription_cancel', 'Subscription Cancelled'),
        ('settings_update', 'Settings Updated'),
        ('other', 'Other'),
    )

    admin_user = models.ForeignKey(AdminUser, on_delete=models.SET_NULL, null=True, related_name="audit_logs")
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    resource_type = models.CharField(max_length=100, null=True, blank=True)  # e.g., 'User', 'Plan'
    resource_id = models.IntegerField(null=True, blank=True)
    description = models.TextField()
    changes = models.JSONField(null=True, blank=True)  # Track what changed
    ip_address = models.CharField(max_length=45, null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=20, default='success', choices=[
        ('success', 'Success'),
        ('failure', 'Failure'),
        ('warning', 'Warning'),
    ])
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['admin_user', '-created_at']),
            models.Index(fields=['action', '-created_at']),
            models.Index(fields=['resource_type', 'resource_id']),
        ]

    def __str__(self):
        return f"{self.admin_user} - {self.action} ({self.created_at})"


class EmailVerification(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="email_verification")
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(hours=24)
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at

    def __str__(self):
        return f"EmailVerification for {self.user.email}"

