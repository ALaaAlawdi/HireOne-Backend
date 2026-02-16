"""Communication helpers façade app.

This module exposes email helper functions from `authapp.email_helpers` so new
modules can depend on a dedicated app namespace while migration continues.
"""

from authapp.email_helpers import (  # noqa: F401
    create_email_account,
    fetch_last_five_emails,
    send_email_with_attachment,
)
