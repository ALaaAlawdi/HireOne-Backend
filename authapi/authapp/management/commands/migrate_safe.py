"""
Safe migration helper — use instead of raw `migrate` / `makemigrations`.

Commands
--------
  python manage.py migrate_safe check         # detect unapplied or conflicting migrations
  python manage.py migrate_safe run           # migrate with pre/post validation
  python manage.py migrate_safe make <app>    # makemigrations for one app (required)
  python manage.py migrate_safe merge         # auto-merge leaf conflicts
  python manage.py migrate_safe fresh         # show what a clean-DB migrate would do

Project migration pattern
-------------------------
All original models lived in `authapp` (migrations 0001-0034 create the tables).
Migration 0035 is a state-only move — it tells Django the models now belong to the
domain apps (jobs, profiles, linkedin, …) without touching the DB.

Each domain app's 0001_initial uses SeparateDatabaseAndState(database_operations=[])
which means it only updates Django's internal state — it NEVER creates tables.
The actual CREATE TABLE already happened in authapp 0001-0034.

Rule of thumb for new migrations
---------------------------------
- Adding a NEW model  → plain migrations.CreateModel (tables will be created)
- Modifying an existing model → plain AlterField / AddField (ALTER TABLE runs)
- Moving models to a new app → SeparateDatabaseAndState(database_operations=[])
- Never run `makemigrations` without specifying the app name.
"""

import io
import sys
from django.core.management.base import BaseCommand, CommandError
from django.core.management import call_command
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.autodetector import MigrationAutodetector
from django.db.migrations.state import ProjectState
from django.apps import apps as django_apps


class Command(BaseCommand):
    help = "Safe migration helper with pre/post validation."

    def add_arguments(self, parser):
        parser.add_argument(
            "action",
            choices=["check", "run", "make", "merge", "fresh"],
            help="Action to perform",
        )
        parser.add_argument(
            "app_label",
            nargs="?",
            help="App label (required for 'make')",
        )

    def handle(self, *args, **options):
        action = options["action"]
        app_label = options.get("app_label")

        if action == "check":
            self._check()
        elif action == "run":
            self._run()
        elif action == "make":
            if not app_label:
                raise CommandError(
                    "You must specify an app label.\n"
                    "  python manage.py migrate_safe make <app_label>\n\n"
                    "Never run makemigrations without an app — it may generate migrations\n"
                    "for the wrong app due to this project's SeparateDatabaseAndState pattern."
                )
            self._make(app_label)
        elif action == "merge":
            self._merge()
        elif action == "fresh":
            self._fresh()

    # ── actions ────────────────────────────────────────────────────────────

    def _check(self):
        self.stdout.write(self.style.MIGRATE_HEADING("Checking migrations …"))

        issues = []

        # 1. Unapplied migrations
        loader = MigrationLoader(connection, ignore_no_migrations=True)
        unapplied = [
            f"  {app}.{name}"
            for (app, name) in loader.graph.leaf_nodes()
            if (app, name) not in loader.applied_migrations
        ]
        if unapplied:
            issues.append(("Unapplied migrations", unapplied))

        # 2. Conflicts (two leaves for same app)
        conflicts = loader.detect_conflicts()
        if conflicts:
            conflict_lines = [
                f"  {app}: {', '.join(names)}" for app, names in conflicts.items()
            ]
            issues.append(("Migration conflicts (run merge action)", conflict_lines))

        # 3. Model changes not yet in a migration
        out = io.StringIO()
        try:
            call_command(
                "makemigrations",
                "--check",
                "--dry-run",
                stdout=out,
                stderr=out,
            )
        except SystemExit as exc:
            if exc.code != 0:
                issues.append(
                    (
                        "Models have changes with no migration",
                        ["  Run: python manage.py migrate_safe make <app_label>"],
                    )
                )

        if issues:
            for title, lines in issues:
                self.stdout.write(self.style.ERROR(f"\n[FAIL] {title}:"))
                for line in lines:
                    self.stdout.write(f"   {line}")
            self.stdout.write("")
            raise CommandError("Migration check failed -- see issues above.")

        self.stdout.write(self.style.SUCCESS("[OK] All migrations are clean."))

    def _run(self):
        self.stdout.write(self.style.MIGRATE_HEADING("Pre-migrate check …"))
        loader = MigrationLoader(connection, ignore_no_migrations=True)
        conflicts = loader.detect_conflicts()
        if conflicts:
            apps_with_conflicts = ", ".join(conflicts.keys())
            raise CommandError(
                f"Migration conflicts detected in: {apps_with_conflicts}\n"
                "Resolve them first:\n"
                "  python manage.py migrate_safe merge"
            )

        self.stdout.write(self.style.MIGRATE_HEADING("Running migrate …"))
        call_command("migrate")

        self.stdout.write(self.style.MIGRATE_HEADING("Post-migrate check …"))
        self._verify_tables()
        self.stdout.write(self.style.SUCCESS("[OK] Migrate completed successfully."))

    def _make(self, app_label):
        # Validate the app exists
        try:
            django_apps.get_app_config(app_label)
        except LookupError:
            installed = [cfg.label for cfg in django_apps.get_app_configs()]
            raise CommandError(
                f"App '{app_label}' not found.\n"
                f"Installed apps: {', '.join(installed)}"
            )

        self.stdout.write(
            self.style.MIGRATE_HEADING(f"Making migrations for '{app_label}' …")
        )
        call_command("makemigrations", app_label)

        # Remind about db_table convention for existing tables
        self.stdout.write(
            self.style.WARNING(
                "\nReminder: if this migration touches an EXISTING table (authapp_*),\n"
                "the model must have  class Meta: db_table = 'authapp_<modelname>'\n"
                "New models can use the default table name (<app>_<modelname>)."
            )
        )

    def _merge(self):
        self.stdout.write(self.style.MIGRATE_HEADING("Merging migration conflicts …"))
        loader = MigrationLoader(connection, ignore_no_migrations=True)
        conflicts = loader.detect_conflicts()
        if not conflicts:
            self.stdout.write(self.style.SUCCESS("No conflicts to merge."))
            return
        call_command("makemigrations", "--merge", "--no-input")

    def _fresh(self):
        self.stdout.write(
            self.style.MIGRATE_HEADING("Migration plan for a fresh database …")
        )
        call_command("migrate", "--plan")

    # ── helpers ────────────────────────────────────────────────────────────

    def _verify_tables(self):
        """Check that every model's db_table actually exists in the database."""
        with connection.cursor() as cursor:
            existing_tables = set(connection.introspection.table_names(cursor))

        missing = []
        for model in django_apps.get_models():
            table = model._meta.db_table
            if table not in existing_tables:
                missing.append(f"  {model._meta.label} → {table}")

        if missing:
            self.stdout.write(self.style.ERROR("Tables missing from DB:"))
            for line in missing:
                self.stdout.write(line)
            self.stdout.write(
                self.style.WARNING(
                    "\nThis usually means a SeparateDatabaseAndState migration ran\n"
                    "before the authapp migration that creates the table.\n"
                    "Fix: ensure authapp/0001_initial runs before the app's 0001_initial."
                )
            )
        else:
            self.stdout.write(self.style.SUCCESS("[OK] All model tables exist."))
