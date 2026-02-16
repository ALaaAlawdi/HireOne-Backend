# HireOne Backend

HireOne Backend is a monorepo containing:

- **`authapi/`**: Django + DRF API for authentication, resume parsing, reporting, job workflows, and Celery tasks.
- **`linkedin/`**: LinkedIn scraping library used by the backend automation flows.

---

## Repository Structure

```text
HireOne-Backend/
├── authapi/                  # Django project
│   ├── authapi/              # Django settings, urls, celery app
│   ├── authapp/              # Core domain logic (auth, jobs, AI, etc.)
│   ├── reporting/            # Reporting app boundary (services/tasks)
│   ├── communications/       # Communications app boundary (email façade)
│   ├── manage.py
│   └── requirements.txt
├── linkedin/                 # Local LinkedIn scraper package
│   ├── linkedin_scraper/
│   ├── tests/
│   └── requirements.txt
├── requirements.txt          # Project-level install entrypoint
└── README.MD
```

---

## Requirements

- Python **3.10+**
- PostgreSQL
- Redis (for Celery broker/result backend + locks)
- (Optional) Docker for local DB/Redis setup

---

## Installation

From the repository root:

```bash
pip install -r requirements.txt
```

This installs:

- backend dependencies from `authapi/requirements.txt`
- local `linkedin/` package in editable mode

---

## Environment Variables

Create `.env` (or export env vars) for runtime configuration. Key variables:

### Django & Core
- `DJANGO_SECRET_KEY`
- `DJANGO_SETTINGS_MODULE` (examples below)

### Database
- `DATABASE_NAME`
- `DATABASE_USER`
- `DATABASE_PASSWORD`
- `DATABASE_HOST`
- `DATABASE_PORT`

### Celery / Redis
- `CELERY_BROKER_URL` (default: `redis://localhost:6379/0`)
- `CELERY_RESULT_BACKEND` (default: `redis://localhost:6379/0`)

### AI / Integrations
- `OPENAI_API_KEY`
- `DEEPSEEK_API_KEY`
- `STEEL_API_KEY`
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_CALLBACK`
- `GOOGLE_REDIRECT_URI_EMAIL`

### Reporting / Email
- `Generate_REPORT`
- `EMAIL_HOST`
- `EMAIL_PORT`
- `EMAIL_HOST_USER`
- `EMAIL_HOST_PASSWORD`
- `IMAP_HOST`
- `IMAP_PORT`

---

## Run the API

```bash
cd authapi
export DJANGO_SETTINGS_MODULE=authapi.settings.local
python manage.py migrate
python manage.py runserver
```

---

## Run Celery

From `authapi/` directory:

```bash
export DJANGO_SETTINGS_MODULE=authapi.settings.local
celery -A authapi worker -l info
celery -A authapi beat -l info
```

---

## Quality Checks

From repo root:

```bash
python -m compileall authapi linkedin
```

From `authapi/`:

```bash
python manage.py check
```

> Note: `manage.py check` requires all runtime dependencies (e.g., `django_extensions`) to be installed.

---

## Notes on Ongoing Refactor

The codebase is being incrementally split into domain apps:

- `reporting` now owns reporting task entrypoints and reporting service façade.
- `communications` provides stable communication/email service façade.

Backward-compatible wrappers remain in `authapp` during migration to avoid breaking imports.
