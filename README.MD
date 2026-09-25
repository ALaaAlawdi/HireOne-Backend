# HireOne Backend

Django-based job application automation platform with LinkedIn scraping, resume parsing, AI preferences, and automated easy-apply.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Prerequisites](#prerequisites)
3. [Quick Start (New Team Member)](#quick-start-new-team-member)
4. [Environment Variables](#environment-variables)
5. [Running — Local Development](#running--local-development)
6. [Running — Production (PM2)](#running--production-pm2)
7. [Docker Services](#docker-services)
8. [Database](#database)
9. [Migrations](#migrations)
10. [Testing](#testing)
11. [API Endpoints](#api-endpoints)
12. [Troubleshooting](#troubleshooting)

---

## Architecture Overview

```
HireOne-Backend/
├── authapi/                        # Django project
│   ├── authapi/                    #   Settings, Celery config, WSGI/ASGI
│   ├── authapp/                    #   Main app: models, views, tasks, scrapers
│   ├── manage.py
│   ├── requirements.txt
│   └── docker-compose.yml          #   PostgreSQL + Redis + Lightpanda containers
├── linkedin/                       # Internal LinkedIn scraper library (Playwright)
│   └── linkedin_scraper/
│       ├── core/                   #   BrowserManager, auth, utils
│       └── scrapers/               #   Job, person, company scrapers
├── scripts/
│   └── smooth_scraper.py           # Smooth.sh API key automation script
├── ecosystem.config.js             # PM2 process config (production)
└── requirements.txt                # Top-level dependencies
```

### Runtime services

| Service | What it does | Managed by |
|---------|-------------|------------|
| **Django / Gunicorn** | REST API | PM2 (`hireone-django`) |
| **Celery worker** | Lightweight tasks (reports, RAG) | PM2 (`hireone-worker`) |
| **Celery browser worker** | LinkedIn scraping (one browser at a time) | PM2 (`hireone-browser`) |
| **Celery beat** | Scheduled job triggers | PM2 (`hireone-beat`) |
| **PostgreSQL** | Primary database | Docker (`hireone-postgres`) |
| **Redis** | Celery broker + task locking | Docker (`hireone-redis`) |
| **Lightpanda** | Headless browser via CDP (replaces Chrome) | Docker (`hireone-lightpanda`) |

---

## Prerequisites

Install these before anything else.

| Tool | Minimum version | Install |
|------|----------------|---------|
| Python | 3.10+ | [python.org](https://www.python.org/downloads/) |
| Docker + Docker Compose | 24+ | [docs.docker.com](https://docs.docker.com/get-docker/) |
| Node.js | 18+ | [nodejs.org](https://nodejs.org/) |
| PM2 | any | `npm install -g pm2` (production only) |

> Lightpanda (headless browser) runs as a Docker container — no separate install needed.

---

## Quick Start (New Team Member)

Follow these steps in order. Run all commands from the repo root unless noted.

### 1. Clone the repo

```bash
git clone https://github.com/ALaaAlawdi/HireOne-Backend.git
cd HireOne-Backend
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
pip install -r authapi/requirements.txt
```

### 4. Set up environment variables

```bash
cp .env.example authapi/.env
```

Open `authapi/.env` and fill in the required values (see [Environment Variables](#environment-variables) below).  
At minimum you need: `DATABASE_*`, `DJANGO_SECRET_KEY`, `OPENAI_API_KEY`.

### 5. Start infrastructure (Docker)

```bash
cd authapi
docker compose up -d
docker run -d --name hireingoneai-postgres -e POSTGRES_DB=hireingoneai -e POSTGRES_USER=hireingoneaiuser -e POSTGRES_PASSWORD=hireingoneaipassword -p 5432:5432 postgres:15
```

This starts PostgreSQL, Redis, and the Lightpanda browser on ports 5432, 6379, and 9222.

Verify they're healthy:

```bash
docker compose ps
```

All three services should show `healthy` or `running`.

### 6. Run database migrations

```bash
cd authapi
python manage.py migrate_safe run --settings=authapi.settings.local
```

> `migrate_safe run` validates the migration graph before applying and confirms every model table exists afterward.
> See the full [Migrations](#migrations) section before touching migration files.

### 7. (Optional) Create a superuser

```bash
cd authapi
python manage.py createsuperuser --settings=authapi.settings.local
```

### 8. Start the development server

```bash
cd authapi
python manage.py runserver --settings=authapi.settings.local
```

API is now available at `http://127.0.0.1:8000`.

### 9. Start Celery (separate terminal)

```bash
cd authapi
export DJANGO_SETTINGS_MODULE=authapi.settings.local

# Default worker (reports, RAG tasks)
celery -A authapi worker --loglevel=info --pool=solo -Q celery

# Browser worker (LinkedIn scraping) — open another terminal
celery -A authapi worker --loglevel=info --pool=solo -Q browser --concurrency=1
```

---

## Environment Variables

Create `authapi/.env` from `.env.example`. All variables are listed here for reference.

### Django

| Variable | Example | Required |
|----------|---------|----------|
| `DJANGO_SETTINGS_MODULE` | `authapi.settings.local` | Yes |
| `DJANGO_SECRET_KEY` | `your-secret-key` | Yes |
| `DEBUG` | `True` | No (default False) |
| `ENVIRONMENT` | `development` | No |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000` | No |
| `LOG_LEVEL` | `INFO` | No |

### Database (PostgreSQL)

| Variable | Example |
|----------|---------|
| `DATABASE_NAME` | `hireone_db` |
| `DATABASE_USER` | `postgres` |
| `DATABASE_PASSWORD` | `yourpassword` |
| `DATABASE_HOST` | `localhost` |
| `DATABASE_PORT` | `5432` |

### Redis

| Variable | Example |
|----------|---------|
| `REDIS_HOST` | `localhost` |
| `REDIS_PORT` | `6379` |

### Lightpanda Browser

| Variable | Default | Notes |
|----------|---------|-------|
| `LIGHTPANDA_CDP_URL` | `http://127.0.0.1:9222` | Use `http://lightpanda:9222` inside Docker network |
| `LIGHTPANDA_DISABLE_TELEMETRY` | `true` | Keeps usage data private |
| `USE_CHROMIUM` | `false` | Set `true` to fall back to Playwright's built-in Chromium |

> **When to use `USE_CHROMIUM=true`**: Lightpanda is Beta — if a specific page breaks, toggle this to instantly revert to Chrome while we investigate.

### External APIs

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | Powers AI preferences and chatbot |
| `STEEL_API_KEY` | Steel cloud browser (CAPTCHA solving for credential verification) |
| `STEEL_PROXY_URL` | Proxy used by Steel sessions |
| `GOOGLE_CLIENT_ID` | Google OAuth sign-in |
| `GOOGLE_CLIENT_SECRET` | Google OAuth sign-in |
| `STRIPE_API_KEY` | Stripe payments |
| `STRIPE_PUBLISHABLE_KEY` | Stripe payments (frontend) |
| `STRIPE_WEBHOOK_SECRET` | Stripe webhook verification |
| `STRIPE_CURRENCY` | e.g. `USD` |

### LinkedIn

| Variable | Description |
|----------|-------------|
| `LINKEDIN_EMAIL` | LinkedIn account for scraping (testing only) |
| `LINKEDIN_PASSWORD` | LinkedIn account password (testing only) |

### Other

| Variable | Example |
|----------|---------|
| `EMAIL_HOST` | `smtp.gmail.com` |
| `EMAIL_PORT` | `587` |
| `EMAIL_HOST_USER` | `your@email.com` |
| `EMAIL_HOST_PASSWORD` | App password |
| `EASY_APPLY_FLASK_URL` | `http://localhost:5000/apply` |

---

## Running — Local Development

All commands from the `authapi/` directory unless noted.

```bash
export DJANGO_SETTINGS_MODULE=authapi.settings.local
```

### Django dev server

```bash
python manage.py runserver
```

### Celery default worker

Handles reports, RAG, scheduling tasks.

```bash
celery -A authapi worker --loglevel=info --pool=solo -Q celery
```

### Celery browser worker

Handles LinkedIn browser automation (one browser open at a time).

```bash
celery -A authapi worker --loglevel=info --pool=solo -Q browser --concurrency=1
```

### Celery beat (task scheduler)

```bash
celery -A authapi beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

---

## Running — Production (PM2)

PM2 keeps all processes alive and restarts them on crash or server reboot.  
All commands from the repo root.

```bash
# Start all services at once (recommended)
pm2 start ecosystem.config.js

# Check status
pm2 status

# Stream logs
pm2 logs                        # all processes
pm2 logs hireone-django
pm2 logs hireone-worker
pm2 logs hireone-browser
pm2 logs hireone-beat

# Restart / stop
pm2 restart ecosystem.config.js
pm2 stop ecosystem.config.js

# Persist across server reboots (run once)
pm2 save
pm2 startup
```

### Production processes

| PM2 name | Role | Queue |
|----------|------|-------|
| `hireone-django` | Gunicorn (3 workers, port 8000) | — |
| `hireone-worker` | Celery — lightweight tasks | `celery` |
| `hireone-browser` | Celery — LinkedIn scraping | `browser` |
| `hireone-beat` | Celery — scheduled triggers | — |

---

## Docker Services

Managed from the `authapi/` directory.

```bash
# Start all (PostgreSQL + Redis + Lightpanda)
docker compose up -d

# Stop (data preserved)
docker compose down

# Stop and wipe all data
docker compose down -v

# View service status and health
docker compose ps

# View Lightpanda browser logs
docker logs hireone-lightpanda

# Verify Lightpanda CDP is ready
curl http://127.0.0.1:9222/json/version
```

### Ports exposed by Docker

| Container | Port | Service |
|-----------|------|---------|
| `hireone-postgres` | 5432 | PostgreSQL |
| `hireone-redis` | 6379 | Redis |
| `hireone-lightpanda` | 9222 | Lightpanda CDP endpoint |

---

## Database

### Connect

```bash
# Via Docker
docker exec -it hireone-postgres psql -U $DATABASE_USER -d $DATABASE_NAME

# Via host psql
psql -h localhost -U $DATABASE_USER -d $DATABASE_NAME
```

---

## Migrations

All migration work must go through `migrate_safe` — never call raw `makemigrations` or `migrate` directly (see [Why](#why-migrate_safe-exists) below).

### Daily commands

```bash
cd authapi

# 1. Apply all pending migrations (validates before + after)
python manage.py migrate_safe run

# 2. Create a migration after editing a model (app name is REQUIRED)
python manage.py migrate_safe make <app_label>
#   examples:
python manage.py migrate_safe make jobs
python manage.py migrate_safe make profiles
python manage.py migrate_safe make linkedin

# 3. Check for problems without changing anything
python manage.py migrate_safe check

# 4. Fix conflicts after merging two branches that both added migrations
python manage.py migrate_safe merge

# 5. Preview what a fresh-database install would do (dry run)
python manage.py migrate_safe fresh
```

### Adding a new model

1. Add the model to the relevant app (e.g. `apps/jobs/models.py`).
2. Set `db_table` in `Meta` only if the table already exists in the DB under an `authapp_*` name — **new models do not need this**.
3. Run:
   ```bash
   python manage.py migrate_safe make jobs
   python manage.py migrate_safe run
   ```

### Adding a field to an existing model

Same as above — just run `make <app>` then `run`. Django generates a standard `AddField` / `AlterField` migration automatically.

### Adding a brand-new app

```bash
# 1. Create the app and add it to INSTALLED_APPS in settings
python manage.py startapp <appname> apps/<appname>

# 2. After writing the models, generate the first migration
python manage.py migrate_safe make <appname>

# 3. Apply
python manage.py migrate_safe run
```

### Why `migrate_safe` exists

This project uses a **`SeparateDatabaseAndState` pattern** in every domain-app `0001_initial` migration.

**Background:** All original models lived in the legacy `authapp` app. Migrations `authapp/0001` through `authapp/0034` physically created the database tables (`authapp_userjobs`, `authapp_userdetails`, …). Later, the models were split into domain apps (`apps/jobs`, `apps/profiles`, etc.) without renaming the tables. To avoid re-creating tables that already existed, each domain app's `0001_initial` uses:

```python
migrations.SeparateDatabaseAndState(
    state_operations=[migrations.CreateModel(...)],  # tells Django's ORM the model exists
    database_operations=[],                           # skips CREATE TABLE — table already exists
)
```

**Consequences for developers:**

| Scenario | What to do |
|----------|-----------|
| Adding a **new model** to a domain app | Normal `migrate_safe make <app>` — generates a standard `CreateModel` migration |
| Adding a **field** to an existing model | Normal `migrate_safe make <app>` — generates `AddField` / `AlterField` |
| **Moving** an existing model to a new app | Use `SeparateDatabaseAndState(database_operations=[])` manually (rare) |
| Fresh database install | Works automatically — `authapp` 0001–0034 create the tables first |

**Never run `makemigrations` without an app label.** Without an app label, Django scans all apps and can assign a migration to the wrong app due to the SeparateDatabaseAndState state entries.

### Table naming convention

| Table age | Naming | Example |
|-----------|--------|---------|
| Pre-refactor (migrated from authapp) | `authapp_<modelname>` | `authapp_userjobs` |
| Post-refactor (new models) | `<app>_<modelname>` (Django default) | `linkedin_smoothaccount` |

New models do **not** need a custom `db_table` — the default Django naming is fine.

### Migration files in version control

- Migration files **must** be committed to git. Never add `*/migrations/*.py` to `.gitignore`.
- When two branches both add a migration to the same app (e.g. both create `jobs/0002_*.py`), a merge conflict occurs. Resolve it:

```bash
git merge <branch>          # conflict on migration files
python manage.py migrate_safe merge   # auto-generates a merge migration
git add apps/jobs/migrations/
git commit -m "merge jobs migrations"
```

### Preview SQL before applying

```bash
cd authapi
python manage.py sqlmigrate <app_label> <migration_name>
# example:
python manage.py sqlmigrate linkedin 0002_smooth_account
```

---

## Testing

```bash
cd authapi

# All tests (local settings)
python manage.py test --settings=authapi.settings.local

# LinkedIn scraper unit tests only (no session needed)
cd ../linkedin
pytest -m unit

# LinkedIn scraper integration tests (requires a saved LinkedIn session)
pytest -m integration
```

> Integration tests need a LinkedIn session file. Generate it once:
> ```bash
> cd linkedin
> python setup_session.py
> ```

---

## API Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| POST | `/api/auth/signup/` | Register new user |
| POST | `/api/login/` | Email/password login |
| POST | `/api/google/signin/` | Google OAuth login |
| GET/POST | `/api/accounts/` | LinkedIn credential management |
| POST | `/api/resume/` | Upload and parse resume (PDF) |
| POST | `/api/preferences/update/` | Update AI job preferences |
| GET | `/api/jobs/easyapply/` | Fetch easy-apply job matches |
| GET | `/api/jobs/noteasyapply/` | Fetch standard job matches |
| GET | `/api/report/` | Generate application report |

Django admin: `http://127.0.0.1:8000/admin/`

---

## Troubleshooting

### `docker compose ps` shows Lightpanda as unhealthy

```bash
docker logs hireone-lightpanda
# If the image isn't pulled yet:
docker pull lightpanda/browser:nightly
docker compose up -d lightpanda
```

### Scraper fails / browser errors

1. Check Lightpanda is responding: `curl http://127.0.0.1:9222/json/version`
2. Temporarily fall back to Chromium by adding `USE_CHROMIUM=true` to your `.env`
3. Make sure `playwright install chromium` has been run (needed only when `USE_CHROMIUM=true`)

### `playwright install chromium` — when is it needed?

Only when `USE_CHROMIUM=true`. With Lightpanda (default), Playwright connects to the Docker container via CDP and does **not** need a local Chromium install.

### LinkedIn rate limiting / CAPTCHA

The browser Celery worker is configured with `concurrency=1` and 90-second staggered scheduling to reduce detection. If you still hit rate limits:
- Check `authapi/authapp/tasks.py` for the wait intervals
- For credential verification, the Steel API handles CAPTCHA solving automatically

### Migrations failing

```bash
# 1. Check what is wrong
python manage.py migrate_safe check

# 2. If there are conflicts (two branches both added a migration to the same app)
python manage.py migrate_safe merge
python manage.py migrate_safe run

# 3. If a single app is in a broken state, reset it
python manage.py migrate <app> zero
python manage.py migrate_safe run

# 4. Verify all tables exist after recovery
python manage.py migrate_safe check
```

> **SeparateDatabaseAndState warning:** if `migrate_safe check` reports missing tables after a
> fresh install, it means a domain-app `0001_initial` ran before `authapp` created the tables.
> This should not happen normally. Force the correct order by running:
> ```bash
> python manage.py migrate authapp
> python manage.py migrate_safe run
> ```

### Redis connection refused

```bash
cd authapi && docker compose up -d redis
# Verify
redis-cli -h localhost ping   # should return PONG
```

---

## Contact

For support: noreply@cleverwayai.com
