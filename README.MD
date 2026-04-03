# HireOne

HireOne is a Django-based job application automation platform with LinkedIn integration, resume parsing, AI-powered user preference generation, and job scraping features.

## Features

- User authentication (email, Google OAuth)
- Resume upload and extraction (PDF parsing)
- LinkedIn credential management and verification
- AI-powered user preferences and chatbot (OpenAI integration)
- Job search and easy apply automation
- Email notifications and reporting
- RESTful API endpoints

---

## Project Structure

```
hire1/
├── authapi/                  # Django project root
│   ├── authapi/              # Settings, celery, wsgi/asgi
│   ├── authapp/              # Main app: models, views, tasks, utils
│   ├── apps/                 # Sub-apps (jobs, profiles, linkedin, ...)
│   ├── manage.py
│   ├── requirements.txt
│   └── docker-compose.yml    # PostgreSQL container
├── linkedin/                 # Playwright LinkedIn scraper library
├── ecosystem.config.js       # PM2 process config (production)
└── README.MD
```

---

## Prerequisites

- Python 3.10+
- Docker (for PostgreSQL)
- Redis (installed on the server/host)
- Node.js + PM2 (`npm install -g pm2`) — production only
- Playwright (`playwright install chromium`)
- OpenAI API key

---

## Environment Variables

Create a `.env` file in the project root (next to `manage.py`) with:

```env
# Django
DJANGO_SETTINGS_MODULE=authapi.settings.production
SECRET_KEY=your-secret-key

# Database (PostgreSQL)
DATABASE_NAME=hireone
DATABASE_USER=hireone
DATABASE_PASSWORD=yourpassword
DATABASE_HOST=localhost
DATABASE_PORT=5432

# Redis / Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# OpenAI
OPENAI_API_KEY=sk-...

# Email
EMAIL_HOST=smtp.example.com
EMAIL_HOST_USER=noreply@example.com
EMAIL_HOST_PASSWORD=yourpassword
```

---

## Setup (first time)

```bash
# 1. Install dependencies
pip install -r authapi/requirements.txt

# 2. Install Playwright browser
playwright install chromium

# 3. Start PostgreSQL via Docker
cd authapi
docker compose up -d
docker run -d --name hireingoneai-postgres -e POSTGRES_DB=hireingoneai -e POSTGRES_USER=hireingoneaiuser -e POSTGRES_PASSWORD=hireingoneaipassword -p 5432:5432 postgres:15

# 4. Apply migrations
cd authapi
python manage.py migrate --settings=authapi.settings.production

# 5. Create admin user (optional)
python manage.py createsuperuser --settings=authapi.settings.production
```

---

## Running — Local Development

All commands run from the `authapi/` directory.

### Django dev server

```bash
# Local settings (SQLite, DEBUG=True)
python manage.py runserver --settings=authapi.settings.local

# Or export once and drop the flag
export DJANGO_SETTINGS_MODULE=authapi.settings.local
python manage.py runserver
```

### Celery worker (local)

```bash
export DJANGO_SETTINGS_MODULE=authapi.settings.local
celery -A authapi worker --loglevel=info --pool=solo
```

### Celery beat (local)

```bash
export DJANGO_SETTINGS_MODULE=authapi.settings.local
celery -A authapi beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

---

## Running — Production (manual PM2 commands)

Use these when you want to start each service individually instead of all at once.
All commands run from the project root (`hire1/`).

```bash
# Set production settings once
export DJANGO_SETTINGS_MODULE=authapi.settings.production
```

### 1. Django server

```bash
pm2 start python \
  --name hireone-django \
  --cwd ./authapi \
  -- manage.py runserver 0.0.0.0:8000
```

### 2. Celery default worker

Handles lightweight tasks: reports, RAG, scheduling.

```bash
pm2 start celery \
  --name hireone-worker \
  --cwd ./authapi \
  -- -A authapi worker --loglevel=info --pool=solo -Q celery --concurrency=2
```

### 3. Celery browser worker

Handles LinkedIn browser automation — concurrency=1 keeps only one browser open at a time.

```bash
pm2 start celery \
  --name hireone-browser \
  --cwd ./authapi \
  -- -A authapi worker --loglevel=info --pool=solo -Q browser --concurrency=1
```

### 4. Celery beat (scheduler)

```bash
pm2 start celery \
  --name hireone-beat \
  --cwd ./authapi \
  -- -A authapi beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

---

## Running — Production with PM2 (recommended)

PM2 keeps all processes alive and restarts them on crash or server reboot.

```bash
# Start all services defined in ecosystem.config.js
pm2 start ecosystem.config.js

# Check status
pm2 status

# Stream logs (all processes)
pm2 logs

# Stream logs for one process
pm2 logs hireone-django
pm2 logs hireone-worker
pm2 logs hireone-browser
pm2 logs hireone-beat

# Restart all
pm2 restart ecosystem.config.js

# Stop all
pm2 stop ecosystem.config.js

# Save process list (survives server reboot)
pm2 save

# Enable auto-start on server boot (run once)
pm2 startup
```

---

## Database

### Start / stop PostgreSQL container

```bash
cd authapi

docker compose up -d        # start
docker compose down         # stop (data is kept)
docker compose down -v      # stop + DELETE all data
```

### Connect to the database

```bash
# Via Docker
docker exec -it hireone-postgres psql -U hireone -d hireone

# Via psql on host
psql -h localhost -U hireone -d hireone
```

### Run migrations

```bash
cd authapi
python manage.py migrate --settings=authapi.settings.production
```

---

## API Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| POST | `/api/auth/signup/` | Register |
| POST | `/api/login/` | Login |
| POST | `/api/google/signin/` | Google OAuth |
| GET/POST | `/api/accounts/` | LinkedIn credentials |
| POST | `/api/resume/` | Upload resume |
| POST | `/api/preferences/update/` | Update preferences |
| GET | `/api/jobs/easyapply/` | Easy apply jobs |
| GET | `/api/jobs/noteasyapply/` | Non-easy apply jobs |
| GET | `/api/report/` | Generate report |

---

## Testing

```bash
cd authapi
python manage.py test --settings=authapi.settings.local
```

---

## Contact

For support: noreply@cleverwayai.com
