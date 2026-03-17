@echo off
title HireOne Dev Server

cd /d "%~dp0authapi"

echo ============================================
echo  Starting HireOne Development Environment
echo ============================================
echo.

REM ── 1. Django Dev Server ─────────────────────
start "Django Server" cmd /k "title Django ^& python manage.py runserver --settings=authapi.settings.local"

REM ── 2. Celery Default Worker (reports, RAG, scheduling) ──────
start "Celery Worker" cmd /k "title Celery Worker ^& celery -A authapi worker --loglevel=info --pool=solo -Q celery --concurrency=2"

REM ── 3. Celery Browser Worker (ONE browser at a time) ─────────
start "Celery Browser" cmd /k "title Celery Browser Worker ^& celery -A authapi worker --loglevel=info --pool=solo -Q browser --concurrency=1"

REM ── 4. Celery Beat (scheduler) ───────────────
start "Celery Beat" cmd /k "title Celery Beat ^& celery -A authapi beat --loglevel=info"

echo.
echo All 4 services started in separate windows:
echo   [1] Django Server
echo   [2] Celery Worker   (reports, RAG - lightweight)
echo   [3] Celery Browser  (job search - 1 browser at a time)
echo   [4] Celery Beat
echo.
echo Close this window or press any key to exit launcher.
pause > nul
