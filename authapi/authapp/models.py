"""
Models have been moved to their domain apps under apps/.
This file re-exports everything so existing imports keep working.

Migration path: authapp/migrations/0035_move_models_to_apps.py
"""
# ── shared constants ──────────────────────────────────────────────
from apps.subscriptions.models import PlanNames, DurationChoices
from apps.profiles.models import LocationFilterChoices, ANSWER_MODE, YES_NO_DEPENDS, YES_NO
from apps.jobs.models import JobStatus
from apps.reports.models import ReportingFrequency, ReportType
from apps.adminpanel.models import AdminRole

# ── accounts ─────────────────────────────────────────────────────
from apps.accounts.models import GoogleAccount

# ── profiles ─────────────────────────────────────────────────────
from apps.profiles.models import (
    UserFiles,
    UserPreferences,
    UserDetails,
    UserExperience,
    UserProjects,
    UserEducation,
    UserCertifications,
    UserCommonQuestions,
    UserFilesRag,
)

# ── linkedin ──────────────────────────────────────────────────────
from apps.linkedin.models import (
    UserLinkedInAccountCredentials,
    SteelProfile,
    UserScraperLogs,
)

# ── jobs ──────────────────────────────────────────────────────────
from apps.jobs.models import UserJobs, AdditionalData, UserApplyTurn

# ── reports ───────────────────────────────────────────────────────
from apps.reports.models import UserReports

# ── subscriptions ─────────────────────────────────────────────────
from apps.subscriptions.models import Plans, UserPlans

# ── payments ─────────────────────────────────────────────────────
from apps.payments.models import (
    StripeCustomer,
    StripePlan,
    StripePaymentIntent,
    StripeWebhookEvent,
)

# ── adminpanel ────────────────────────────────────────────────────
from apps.adminpanel.models import AdminUser, AdminAuditLog

# keep django.contrib.auth.models.User importable via authapp.models
from django.contrib.auth.models import User

__all__ = [
    # constants / enums
    'PlanNames', 'DurationChoices', 'LocationFilterChoices',
    'ANSWER_MODE', 'YES_NO_DEPENDS', 'YES_NO',
    'JobStatus', 'ReportingFrequency', 'ReportType', 'AdminRole',
    # accounts
    'GoogleAccount',
    # profiles
    'UserFiles', 'UserPreferences', 'UserDetails', 'UserExperience',
    'UserProjects', 'UserEducation', 'UserCertifications',
    'UserCommonQuestions', 'UserFilesRag',
    # linkedin
    'UserLinkedInAccountCredentials', 'SteelProfile', 'UserScraperLogs',
    # jobs
    'UserJobs', 'AdditionalData', 'UserApplyTurn',
    # reports
    'UserReports',
    # subscriptions
    'Plans', 'UserPlans',
    # payments
    'StripeCustomer', 'StripePlan', 'StripePaymentIntent', 'StripeWebhookEvent',
    # adminpanel
    'AdminUser', 'AdminAuditLog',
    # auth
    'User',
]
