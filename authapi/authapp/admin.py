from django.contrib import admin

from apps.accounts.models import GoogleAccount
from apps.jobs.models import UserJobs, AdditionalData, UserApplyTurn
from apps.profiles.models import (
    UserFiles, UserPreferences, UserDetails,
    UserExperience, UserProjects, UserEducation,
    UserCertifications, UserCommonQuestions, UserFilesRag,
)
from apps.linkedin.models import (
    UserLinkedInAccountCredentials, SteelProfile,
    UserScraperLogs, SmoothAccount,
)
from apps.reports.models import UserReports
from apps.subscriptions.models import Plans, UserPlans
from apps.payments.models import StripeCustomer, StripePlan, StripePaymentIntent, StripeWebhookEvent
from apps.adminpanel.models import AdminUser, AdminAuditLog


@admin.register(UserJobs)
class UserJobsAdmin(admin.ModelAdmin):
    list_display = ("user_id", "job_title", "status", "is_easy_apply", "updated_at")
    list_filter = ("status", "is_easy_apply")
    search_fields = ("job_title", "job_url")


@admin.register(SmoothAccount)
class SmoothAccountAdmin(admin.ModelAdmin):
    list_display = ("user", "smooth_email", "smooth_api_key")
    search_fields = ("user__username", "smooth_email")


@admin.register(UserLinkedInAccountCredentials)
class UserLinkedInAccountCredentialsAdmin(admin.ModelAdmin):
    list_display = ("user_id", "linkedin_email", "is_authorized")
    list_filter = ("is_authorized",)
    search_fields = ("linkedin_email",)


@admin.register(UserPlans)
class UserPlansAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "is_active", "start_date", "end_date")
    list_filter = ("is_active",)
    search_fields = ("user__username",)


@admin.register(Plans)
class PlansAdmin(admin.ModelAdmin):
    list_display = ("name", "price", "duration")


@admin.register(UserReports)
class UserReportsAdmin(admin.ModelAdmin):
    list_display = ("user_id", "reporting_frequency", "report_type", "is_pending", "delivered_on")
    list_filter = ("reporting_frequency", "report_type", "is_pending")


@admin.register(StripeCustomer)
class StripeCustomerAdmin(admin.ModelAdmin):
    list_display = ("user", "stripe_customer_id")
    search_fields = ("user__username", "stripe_customer_id")


@admin.register(AdminUser)
class AdminUserAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)


# Simple registrations
admin.site.register(GoogleAccount)
admin.site.register(AdditionalData)
admin.site.register(UserApplyTurn)
admin.site.register(UserFiles)
admin.site.register(UserPreferences)
admin.site.register(UserDetails)
admin.site.register(UserExperience)
admin.site.register(UserProjects)
admin.site.register(UserEducation)
admin.site.register(UserCertifications)
admin.site.register(UserCommonQuestions)
admin.site.register(UserFilesRag)
admin.site.register(SteelProfile)
admin.site.register(UserScraperLogs)
admin.site.register(StripePlan)
admin.site.register(StripePaymentIntent)
admin.site.register(StripeWebhookEvent)
admin.site.register(AdminAuditLog)
