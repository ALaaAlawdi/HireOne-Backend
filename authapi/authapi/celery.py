import os

from celery import Celery


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "authapi.settings.local")

app = Celery("hireOne")

app.config_from_object("django.conf:settings", namespace="CELERY")

app.autodiscover_tasks()