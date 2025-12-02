from .base import *

DEBUG = True

ALLOWED_HOSTS = ["*"]  # dev convenience

# CORS – allow everything in development
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True

# CSRF trusted for React dev server
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://localhost:5500",
]

# Email → print to console (don't send real emails locally)
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Celery → run tasks synchronously (instant feedback)
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_WORKER_POOL = "solo"  # Windows friendly

# Security settings OFF in dev
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False

X_FRAME_OPTIONS = "ALLOWALL"  # or "SAMEORIGIN"