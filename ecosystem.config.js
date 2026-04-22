module.exports = {
  apps: [
    {
      name: "hireone-api",
      cwd: "./authapi",
      script: "python",
      args: "manage.py runserver 0.0.0.0:8000 --settings=authapi.settings.local",
      autorestart: true,
      watch: false,
      env: { PYTHONUNBUFFERED: "1" },
    },
    {
      name: "hireone-worker",
      cwd: "./authapi",
      script: "python",
      args: "-m celery -A authapi worker -l info -Q browser --concurrency=1",
      autorestart: true,
      watch: false,
      env: { PYTHONUNBUFFERED: "1" },
    },
    {
      name: "hireone-beat",
      cwd: "./authapi",
      script: "python",
      args: "-m celery -A authapi beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler",
      autorestart: true,
      watch: false,
      env: { PYTHONUNBUFFERED: "1" },
    },
  ],
};
