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

## Project Structure

```
authapi/
  ├── authapi/         # Django project settings, celery, wsgi/asgi
  ├── authapp/         # Main app: models, views, utils, migrations
  ├── media/           # Uploaded files (resumes, etc.)
  ├── resumes/         # Resume storage
  ├── user_x/          # Per-user folders
  ├── db.sqlite3       # Default SQLite DB (for dev)
  ├── manage.py        # Django management script
  ├── requirements.txt # Python dependencies
  ├── email.html       # Email templates
  └── app.log          # Log files
.env                   # Environment variables
README.MD              # This file
```

## Prerequisites

- Python 3.10+
- Docker (for PostgreSQL)
- Node.js (if using frontend)
- [Playwright](https://playwright.dev/python/) (for LinkedIn automation)
- OpenAI API key (for AI features)

## Setup

1. **Clone the repository**
   ```sh
   git clone <your-repo-url>
   cd hire1
   ```

2. **Install Python dependencies**
   ```sh
   pip install -r authapi/requirements.txt
   ```

3. **Configure environment variables**
   - Copy `.env.example` to `.env` and fill in required values (DB, OpenAI, Google OAuth, email, etc.)

4. **Run PostgreSQL with Docker**
   ```sh
   docker run -d --name my_postgres \
     -e POSTGRES_USER=postgres \
     -e POSTGRES_PASSWORD=postgres \
     -e POSTGRES_DB=postgres \
     -p 5432:5432 postgres
   ```

5. **Apply migrations**
   ```sh
   cd authapi
   python manage.py migrate
   ```

6. **Create superuser (optional)**
   ```sh
   python manage.py createsuperuser
   ```

## Running the Application

### Django Server

```sh
cd authapi
python manage.py runserver
```

### Celery Worker & Beat


```sh
celery -A authapi beat --loglevel=info
celery -A authapi worker --loglevel=info --pool=solo
```


### Database Access

- Connect to PostgreSQL:
  ```sh
  psql -h localhost -U postgres -d postgres
  ```

- Or via Docker:
  ```sh
  docker exec -it my_postgres psql -U postgres -d postgres
  ```

## API Endpoints

See [authapi/authapp/urls.py](authapi/authapp/urls.py) for a full list. Common endpoints:

- `/api/auth/signup/` – User registration
- `/api/login/` – User login
- `/api/google/signin/` – Google OAuth
- `/api/accounts/` – LinkedIn credentials
- `/api/resume/` – Resume upload
- `/api/preferences/update/` – Update user preferences
- `/api/jobs/easyapply/` – Easy apply jobs
- `/api/jobs/noteasyapply/` – Non-easy apply jobs
- `/api/report/` – Generate user report


## Frontend

- Preferences form: [http://127.0.0.1:8000/api/preferences/get-form/](http://127.0.0.1:8000/api/preferences/get-form/)

## Testing

- Run Django tests:
  ```sh
  python manage.py test
  ```

## License

MIT (or specify your license)

## Contact

For support, email: noreply@cleverwayai.com

---

*See [authapi/authapp/utils.py](authapi/authapp/utils.py) and [authapi/authapp/views.py](authapi/authapp/views.py) for implementation details.*

---

## 5. Run the Project

### 🔹 Local Development (Recommended)

#### Using `--settings` parameter
```bash
python manage.py runserver --settings=authapi.settings.local

Mac/Linux

```bash
export DJANGO_SETTINGS_MODULE=authapi.settings.local

Windows PowerShell

$env:DJANGO_SETTINGS_MODULE="authapi.settings.local"

Production
Set the environment variable

export DJANGO_SETTINGS_MODULE=authapi.settings.production

export DJANGO_SETTINGS_MODULE=authapi.settings.local
celery -A authapi worker -l info

export DJANGO_SETTINGS_MODULE=authapi.settings.production
celery -A authapi worker -l info -c 4  # Use more concurrency (-c 4) in production

Create database

docker rm -f hireingoneai-db; docker volume rm hireone_pgdata; docker run -d --name hireingoneai-db -v hireone_pgdata:/var/lib/postgresql/data -e POSTGRES_DB= -e POSTGRES_USER= -e POSTGRES_PASSWORD= -p 5432:5432 postgres:15
