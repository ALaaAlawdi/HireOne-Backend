

from pathlib import Path
from celery.schedules import crontab
import sys
from corsheaders.defaults import default_headers

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent

# Add project root to sys.path to allow importing packages like 'linkedin'
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from celery.schedules import crontab

from dotenv import load_dotenv
import os

load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)
# Also load authapi/.env for any local overrides (Docker DB/Redis vars, etc.)
load_dotenv(dotenv_path=BASE_DIR / "authapi" / ".env", override=False)


# SECURITY WARNING: keep the secret key used in production secret!
# ────────────────────────────────────────────────────────────────
# SECURITY & KEYS (always from env, no unsafe defaults!)
# ────────────────────────────────────────────────────────────────
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")  # ← MUST be set in every .env

# ────────────────────────────────────────────────────────────────
# STRIPE CONFIGURATION
# ────────────────────────────────────────────────────────────────
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")
STRIPE_CURRENCY = os.getenv("STRIPE_CURRENCY", "USD")



SESSION_ENGINE = "django.contrib.sessions.backends.db"  # or use cache or signed_cookies

# ────────────────────────────────────────────────────────────────
# APPLICATIONS
# ────────────────────────────────────────────────────────────────
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_celery_beat",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "authapp",
    "apps.core",
    "apps.accounts",
    "apps.profiles",
    "apps.linkedin",
    "apps.jobs",
    "apps.reports",
    "apps.subscriptions",
    "apps.payments",
    "apps.adminpanel",
    "django_extensions",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",  
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


CORS_ALLOW_HEADERS = list(default_headers) + [
    "accept",
    "authorization",
    "content-type",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
]


ROOT_URLCONF = "authapi.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "authapi.wsgi.application"


# ────────────────────────────────────────────────────────────────
# DATABASE (always from env)
# ────────────────────────────────────────────────────────────────
DATABASE_NAME = os.getenv("DATABASE_NAME")
DATABASE_USER = os.getenv("DATABASE_USER")
DATABASE_PASSWORD = os.getenv("DATABASE_PASSWORD")
DATABASE_HOST = os.getenv("DATABASE_HOST")
DATABASE_PORT = os.getenv("DATABASE_PORT")


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": DATABASE_NAME,
        "USER": DATABASE_USER,
        "PASSWORD": DATABASE_PASSWORD,
        "HOST": DATABASE_HOST,
        "PORT": DATABASE_PORT,
        "CONN_MAX_AGE": 999,
    }
}


# ────────────────────────────────────────────────────────────────
# PASSWORD VALIDATION & REST FRAMEWORK
# ────────────────────────────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
    ],
}

# ────────────────────────────────────────────────────────────────
# INTERNATIONALIZATION
# ────────────────────────────────────────────────────────────────
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ────────────────────────────────────────────────────────────────
# STATIC & MEDIA
# ────────────────────────────────────────────────────────────────
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
RAG_FILES_ROOT = BASE_DIR / "rag_files"
os.makedirs(RAG_FILES_ROOT, exist_ok=True)

# ────────────────────────────────────────────────────────────────
# CELERY (common part)
# ────────────────────────────────────────────────────────────────
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
CELERY_ACCEPT_CONTENT = ["application/json"]

# Route browser-heavy tasks to a dedicated queue.
# That queue's worker is started with --concurrency=1 so only
# ONE browser opens at a time, protecting the server on low RAM.
CELERY_TASK_ROUTES = {
    "authapp.tasks.run_job_search_for_single_user": {"queue": "browser"},
    "authapp.tasks.run_scraper_for_single_user":    {"queue": "browser"},
    "authapp.tasks.run_smooth_apply_for_user":      {"queue": "browser"},
}

# Prefetch=1 means a worker takes only one task at a time from the queue,
# which prevents tasks from being "grabbed" before the previous one finishes.
CELERY_WORKER_PREFETCH_MULTIPLIER = 1


# ────────────────────────────────────────────────────────────────
# EMAIL (common – will be overridden in local.py)
# ────────────────────────────────────────────────────────────────
# Email backend configuration
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.getenv("EMAIL_HOST", "premium339-1.web-hosting.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "465"))
EMAIL_USE_SSL = True
EMAIL_USE_TLS = False
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "noreply@hireoneai.com")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "e74YytCDCBTtkMP")
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER
SERVER_EMAIL = EMAIL_HOST_USER
# Timeout (optional)
EMAIL_TIMEOUT = 30  # seconds

#---------------------------------------------------------------
# imp 
#---------------------------------------------------------------
IMAP_HOST = os.getenv("IMAP_HOST", "premium339-1.web-hosting.com")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))

# ────────────────────────────────────────────────────────────────
# THIRD PARTY KEYS (always from env)
# ────────────────────────────────────────────────────────────────
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_CALLBACK")
FRONTEND_URL= os.getenv("FRONTEND_URL")
FRONTEND_CONNECT_LINKEDIN_TAP=os.getenv("FRONTEND_CONNECT_LINKEDIN_TAP")
GOOGLE_REDIRECT_URI_EMAIL=os.getenv("GOOGLE_REDIRECT_URI_EMAIL")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
STEEL_API_KEY = os.getenv("STEEL_API_KEY")
HIREONE_API = os.getenv("HIREONE_API")

# cpanel email config
CPANEL_URL = os.getenv("CPANEL_URL")
CPANEL_USERNAME = os.getenv("CPANEL_USERNAME")
CPANEL_API_TOKEN = os.getenv("CPANEL_API_TOKEN")
DOMAIN_NAME = os.getenv("DOMAIN_NAME")

Generate_REPORT = os.getenv("Generate_REPORT")
# ────────────────────────────────────────────────────────────────
# CELERY BEAT SCHEDULE
# ────────────────────────────────────────────────────────────────
CELERY_BEAT_SCHEDULE = {
    # "search_for_jobs_after_24_hours": {
    #     "task": "authapp.tasks.run_job_search_for_all_users",
    #     "schedule": 60,
    #     # "schedule": crontab(minute=30, hour="1,6,10,21"),
    # },
    # "apply_for_user_jobs_every_hour": {
    #     "task": "authapp.tasks.run_single_scraper",
    #    "schedule": crontab(minute="*/1"),  # every 10 minutes
    #     # "schedule": crontab(
    #     #         minute=30,
    #     #         hour="*",
    #     #     ),  # runs 00:30, 01:30, 02:30, ... 23:30
    # },
    # "report_frequency": {
    #     "task": "authapp.tasks.report_frequency",
    #     "schedule": crontab(minute=0, hour="*/2"),
    #     # "schedule": 60,
    # },
    # "change_report_frequency":{
    #     "task":"authapp.tasks.change_report_frequency",
    #    "schedule": crontab(minute=0, hour="*/2"),
    #     # "schedule": 60,
    # },
    "smooth_apply_for_all_users_daily": {
        "task": "authapp.tasks.run_smooth_apply_for_all_users",
        "schedule": crontab(minute=0, hour=9),  # 09:00 UTC every day
        # To change time: adjust hour/minute above.
        # Examples:
        #   hour=8,  minute=30  → 08:30 UTC
        #   hour="9,18"         → 09:00 and 18:00 UTC (twice a day)
    },
    # "report_frequency": {
    #     "task": "authapp.tasks.report_frequency",
    #     "schedule": crontab(minute=0, hour="*/2"),
    #     # "schedule": 60,
    # },
    # "change_report_frequency":{
    #     "task":"authapp.tasks.change_report_frequency",
    #    "schedule": crontab(minute=0, hour="*/2"),
    #     # "schedule": 60,
    # },

    
}


# ────────────────────────────────────────────────────────────────
# GOOGLE SCOPES
# ────────────────────────────────────────────────────────────────
GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/gmail.readonly",

]

GOOGLE_GMAIL_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/gmail.readonly",
]

# ────────────────────────────────────────────────────────────────
# CORS SETTINGS
# ────────────────────────────────────────────────────────────────
# SESSION_COOKIE_SECURE = True
# CSRF_COOKIE_SECURE = True
# SECURE_HSTS_SECONDS = 31536000  # one year
# SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# SECURE_HSTS_PRELOAD = True
# CORS_ALLOW_ALL_ORIGINS = True
# CORS_ALLOW_CREDENTIALS = True
# X_FRAME_OPTIONS = 'ALLOWALL'
# X_FRAME_OPTIONS = 'DENY'


# # Windows-specific Celery settings
# CELERY_WORKER_POOL = "solo"  # Use solo pool instead of prefork for Windows
# CELERY_WORKER_CONCURRENCY = 1  # Limit to 1 worker process
# CELERY_TASK_ALWAYS_EAGER = False  # Keep async execution
# CELERY_WORKER_PREFETCH_MULTIPLIER = 1  # Reduce prefetch for Windows

# # Additional Windows compatibility settings
# CELERY_WORKER_DISABLE_RATE_LIMITS = True
# CELERY_WORKER_MAX_TASKS_PER_CHILD = 1000