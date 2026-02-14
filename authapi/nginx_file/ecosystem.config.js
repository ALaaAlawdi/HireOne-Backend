module.exports = {
  apps: [
    {
      name: "hireone-django", // Django Backend
      script: "manage.py",
      args: "runserver 0.0.0.0:8000",
      interpreter: "/usr/bin/python3",
      cwd: "/var/www/hireone-backend",
      autorestart: true,
      watch: false,
      max_memory_restart: "500M",
    },
    {
      name: "hireone-flask", // Flask Easy Apply
      script: "flask",
      args: "run --host=0.0.0.0 --port=5000",
      interpreter: "/usr/bin/python3",
      cwd: "/var/www/hireone-flask",
      autorestart: true,
      watch: false,
      max_memory_restart: "500M",
    },
  ],
};