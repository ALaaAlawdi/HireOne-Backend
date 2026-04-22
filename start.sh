#!/bin/bash
# HireOne Backend — start everything in one command
# Usage: bash start.sh

set -e

cd "$(dirname "$0")/authapi"

SETTINGS="authapi.settings.local"

echo ">>> Running migrations..."
python manage.py migrate --settings=$SETTINGS

echo ">>> Seeding default plans..."
python manage.py seed_plans --settings=$SETTINGS

echo ">>> Installing Playwright browsers (safe to skip if already done)..."
playwright install chromium --with-deps 2>/dev/null || true

echo ">>> Starting Django server..."
python manage.py runserver 0.0.0.0:8000 --settings=$SETTINGS &
DJANGO_PID=$!

echo ">>> Starting Celery worker (browser queue, concurrency=1)..."
celery -A authapi worker -l info -Q browser --concurrency=1 &
CELERY_PID=$!

echo ">>> Starting Celery beat (scheduler)..."
celery -A authapi beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler &
BEAT_PID=$!

echo ""
echo "=============================="
echo " HireOne is running!"
echo " Django:       http://0.0.0.0:8000"
echo " Admin:        http://0.0.0.0:8000/admin/"
echo "=============================="
echo " Press Ctrl+C to stop all processes"
echo ""

# Stop all on Ctrl+C
trap "echo 'Stopping...'; kill $DJANGO_PID $CELERY_PID $BEAT_PID 2>/dev/null; exit 0" SIGINT SIGTERM

wait
