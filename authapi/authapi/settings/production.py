from .base import *

DEBUG = False

# Put your real domains here – NEVER use "*"
ALLOWED_HOSTS = [
    "cleverwayai.com",
    "www.cleverwayai.com",
    # "api.cleverwayai.com",  # if you use subdomain
]

# Production security headers
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

X_FRAME_OPTIONS = "DENY"

# CORS – only your real frontend
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = [
    "https://cleverwayai.com",
    "https://www.cleverwayai.com",
]
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = [
    "https://cleverwayai.com",
    "https://www.cleverwayai.com",
]

# Email – real SMTP
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_USE_TLS = True   # port 587
# EMAIL_USE_SSL = True  # if you switch to port 465

# Celery – real async (remove Windows hacks if server is Linux)
CELERY_TASK_ALWAYS_EAGER = False
# Remove these lines on Linux server:
# CELERY_WORKER_POOL = "solo"
# CELERY_WORKER_CONCURRENCY = 1