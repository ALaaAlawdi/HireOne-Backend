/**
 * PM2 Ecosystem Config — HireOne Production
 *
 * Usage:
 *   pm2 start ecosystem.config.js          # start all
 *   pm2 restart ecosystem.config.js        # restart all
 *   pm2 stop ecosystem.config.js           # stop all
 *   pm2 logs                               # stream all logs
 *   pm2 save                               # persist process list
 *   pm2 startup                            # auto-start on server reboot
 */

module.exports = {
  apps: [
    // ── 1. Django (Gunicorn) ─────────────────────────────────────
    {
      name: "hireone-django",
      script: "gunicorn",
      args: [
        "authapi.wsgi:application",
        "--bind", "0.0.0.0:8000",
        "--workers", "3",
        "--timeout", "120",
        "--access-logfile", "-",   // stdout → pm2 captures it
      ].join(" "),
      cwd: "./authapi",
      interpreter: "none",
      autorestart: true,
      watch: false,
      max_restarts: 10,
      env: {
        DJANGO_SETTINGS_MODULE: "authapi.settings.production",
      },
    },

    // ── 2. Celery Default Worker (lightweight tasks) ─────────────
    {
      name: "hireone-worker",
      script: "celery",
      args: "-A authapi worker --loglevel=info --pool=solo -Q celery --concurrency=2",
      cwd: "./authapi",
      interpreter: "none",
      autorestart: true,
      watch: false,
      max_restarts: 10,
      env: {
        DJANGO_SETTINGS_MODULE: "authapi.settings.production",
      },
    },

    // ── 3. Celery Browser Worker (parallel browsers) ─────────────
    {
      name: "hireone-browser",
      script: "celery",
      args: "-A authapi worker --loglevel=info --pool=prefork -Q browser --concurrency=3",
      cwd: "./authapi",
      interpreter: "none",
      autorestart: true,
      watch: false,
      max_restarts: 5,          // fewer restarts — browser crashes are noisy
      min_uptime: "10s",        // must stay up 10s before counted as started
      env: {
        DJANGO_SETTINGS_MODULE: "authapi.settings.production",
        USE_CHROMIUM: "true",
      },
    },

    // ── 4. Celery Beat (scheduler) ───────────────────────────────
    {
      name: "hireone-beat",
      script: "celery",
      args: "-A authapi beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler",
      cwd: "./authapi",
      interpreter: "none",
      autorestart: true,
      watch: false,
      max_restarts: 10,
      env: {
        DJANGO_SETTINGS_MODULE: "authapi.settings.production",
      },
    },
  ],
};
