"""Reporting service façade app.

This module exposes reporting functions from `authapp.report_service` so reporting
logic can be consumed from a dedicated Django app namespace while the codebase is
incrementally migrated.
"""

from authapp.report_service import (  # noqa: F401
    generate_report_html,
    get_user_preferences_form_html,
    prepare_job_report_data,
    send_login_error_email,
)
