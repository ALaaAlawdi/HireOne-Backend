"""
start.py  –  LOCAL development launcher.
             Runs Django dev server + Celery Worker + Browser Worker + Beat
             all in one terminal with colour-coded output.

Usage:
    python start.py

Press Ctrl+C to stop all processes.

────────────────────────────────────────
PRODUCTION → use PM2 instead:
    pm2 start ecosystem.config.js
    pm2 save          # persist across reboots
    pm2 startup       # auto-start on server boot
    pm2 logs          # tail all logs
────────────────────────────────────────
"""
import subprocess
import sys
import os
import threading
import signal

BASE_DIR = os.path.join(os.path.dirname(__file__), "authapi")

SERVICES = [
    {
        "name": "Django",
        "color": "\033[92m",   # green
        "cmd": [sys.executable, "manage.py", "runserver", "--settings=authapi.settings.local"],
    },
    {
        # Handles lightweight tasks: reports, RAG, scheduling dispatchers
        "name": "Worker",
        "color": "\033[94m",   # blue
        "cmd": ["celery", "-A", "authapi", "worker",
                "--loglevel=info", "--pool=solo",
                "-Q", "celery",          # default queue only
                "--concurrency=10"],
    },
    {
        # Handles browser tasks ONE AT A TIME to protect server RAM/CPU
        "name": "Browser",
        "color": "\033[95m",   # magenta
        "cmd": ["celery", "-A", "authapi", "worker",
                "--loglevel=info", "--pool=solo",
                "-Q", "browser",         # browser queue only
                "--concurrency=10"],      # ← only 1 browser at a time
    },
    {
        "name": "Beat  ",
        "color": "\033[93m",   # yellow
        "cmd": ["celery", "-A", "authapi", "beat", "--loglevel=info"],
    },
]

RESET = "\033[0m"
BOLD  = "\033[1m"
RED   = "\033[91m"

processes = []


def stream_output(proc, name, color):
    """Read stdout+stderr from a process and prefix each line with the service name."""
    prefix = f"{color}{BOLD}[{name}]{RESET} "
    for line in iter(proc.stdout.readline, b""):
        try:
            print(prefix + line.decode("utf-8", errors="replace").rstrip())
        except Exception:
            pass


def start_service(service):
    proc = subprocess.Popen(
        service["cmd"],
        cwd=BASE_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=os.environ.copy(),
    )
    processes.append(proc)
    thread = threading.Thread(
        target=stream_output,
        args=(proc, service["name"], service["color"]),
        daemon=True,
    )
    thread.start()
    return proc


def shutdown(signum=None, frame=None):
    print(f"\n{RED}{BOLD}Shutting down all services...{RESET}")
    for proc in processes:
        try:
            proc.terminate()
        except Exception:
            pass
    for proc in processes:
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    print(f"{RED}All services stopped.{RESET}")
    sys.exit(0)


if __name__ == "__main__":
    # Enable ANSI colors on Windows
    if sys.platform == "win32":
        os.system("")

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    print(f"\n{BOLD}{'=' * 54}")
    print(f"  HireOne  ·  LOCAL Development Environment")
    print(f"  (for production: pm2 start ecosystem.config.js)")
    print(f"{'=' * 54}{RESET}\n")

    for service in SERVICES:
        print(f"{service['color']}{BOLD}Starting {service['name'].strip()}...{RESET}")
        start_service(service)

    print(f"\n{BOLD}All services running. Press Ctrl+C to stop all.{RESET}\n")

    try:
        # Keep the main thread alive
        for proc in processes:
            proc.wait()
    except KeyboardInterrupt:
        shutdown()
