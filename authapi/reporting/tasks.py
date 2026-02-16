"""Reporting task entrypoints.

This module exposes report-related Celery tasks under the `reporting` app namespace
while delegating implementation to the existing authapp tasks during migration.
"""

from celery import shared_task


@shared_task
def report_frequency():
    from authapp.tasks import report_frequency as authapp_report_frequency

    return authapp_report_frequency()


@shared_task
def change_report_frequency():
    from authapp.tasks import change_report_frequency as authapp_change_report_frequency

    return authapp_change_report_frequency()
