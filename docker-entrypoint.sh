#!/bin/bash
set -e

SETTINGS="authapi.settings.local"

wait_for_migrations() {
    echo ">>> Waiting for database and migrations to be ready..."
    python - <<'EOF'
import time, os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "authapi.settings.local")
django.setup()
from django.db import connection
while True:
    try:
        connection.ensure_connection()
        from django_celery_beat.models import CrontabSchedule
        CrontabSchedule.objects.count()
        print("Database is ready.")
        break
    except Exception as e:
        print(f"Waiting for DB tables... ({e})")
        time.sleep(4)
EOF
}

if [ "$SERVICE" = "api" ]; then
    echo ">>> Running migrations..."
    python manage.py migrate --settings=$SETTINGS || {
        echo ">>> Migration conflict detected — syncing state with --fake-initial..."
        python manage.py migrate --fake-initial --settings=$SETTINGS
        python manage.py migrate --settings=$SETTINGS
    }

    echo ">>> Seeding default plans..."
    python manage.py seed_plans --settings=$SETTINGS

    echo ">>> Collecting static files..."
    python manage.py collectstatic --noinput --settings=$SETTINGS

    echo ">>> Starting Django server..."
    exec python manage.py runserver 0.0.0.0:8000 --settings=$SETTINGS

elif [ "$SERVICE" = "worker" ]; then
    wait_for_migrations
    echo ">>> Starting Celery worker..."
    exec python -m celery -A authapi worker -l info -Q browser,celery --concurrency=1

elif [ "$SERVICE" = "beat" ]; then
    wait_for_migrations
    echo ">>> Starting Celery beat..."
    exec python -m celery -A authapi beat -l info \
        --scheduler django_celery_beat.schedulers:DatabaseScheduler

else
    echo "ERROR: SERVICE env var must be one of: api, worker, beat"
    exit 1
fi
