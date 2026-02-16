import email
import imaplib
from email.header import decode_header

import requests
from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from .logger import setup_logger


logger = setup_logger(__name__)


def create_email_account(email: str, password: str) -> bool:
    """Create an email account using cPanel API."""
    try:
        payload = {
            "email": email,
            "password": password,
            "domain": settings.DOMAIN_NAME,
            "quota": 0,
        }
        headers = {
            "Authorization": f"cpanel {settings.CPANEL_USERNAME}:{settings.CPANEL_API_TOKEN}"
        }

        response = requests.post(settings.CPANEL_URL, json=payload, headers=headers)
        if response.status_code == 200:
            logger.info(f"Email account created successfully: {email}")
            return True

        logger.error(f"Failed to create email account: {response.text}")
        return False
    except Exception as e:
        logger.error(f"Error creating email account: {str(e)}")
        return False


def send_email_with_attachment(subject, message, recipient_list, file_path, from_email=None):
    """Send email with file attachment."""
    try:
        sender = from_email or settings.DEFAULT_FROM_EMAIL

        email_message = EmailMultiAlternatives(
            subject=subject,
            body=message,
            from_email=sender,
            to=recipient_list,
        )
        email_message.attach_file(file_path)
        email_message.send(fail_silently=False)

        logger.info(f"Email with attachment sent to {recipient_list}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email with attachment: {str(e)}")
        return False


def _extract_plain_text_body(message_obj):
    if message_obj.is_multipart():
        for part in message_obj.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition"))
            if content_type == "text/plain" and "attachment" not in content_disposition:
                try:
                    payload = part.get_payload(decode=True)
                    return payload.decode() if payload else ""
                except Exception:
                    return ""
        return ""

    try:
        payload = message_obj.get_payload(decode=True)
        return payload.decode() if payload else ""
    except Exception:
        return str(message_obj.get_payload())


def fetch_last_five_emails():
    """Fetch the latest five emails from inbox over IMAP."""
    mail = None
    try:
        mail = imaplib.IMAP4_SSL(settings.IMAP_HOST, settings.IMAP_PORT)
        mail.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
        mail.select("INBOX")

        status, messages = mail.search(None, "ALL")
        if status != "OK":
            return {"success": False, "error": "Failed to search emails"}

        email_ids = messages[0].split()
        last_five_ids = email_ids[-5:] if len(email_ids) >= 5 else email_ids

        emails_list = []
        for email_id in reversed(last_five_ids):
            status, msg_data = mail.fetch(email_id, "(RFC822)")
            if status != "OK":
                continue

            for response_part in msg_data:
                if not isinstance(response_part, tuple):
                    continue

                msg = email.message_from_bytes(response_part[1])
                subject = decode_header(msg.get("Subject", ""))[0][0]
                if isinstance(subject, bytes):
                    subject = subject.decode(errors="replace")

                emails_list.append(
                    {
                        "id": email_id.decode(),
                        "subject": subject,
                        "from": msg.get("From"),
                        "date": msg.get("Date"),
                        "body": _extract_plain_text_body(msg),
                    }
                )

        return {"success": True, "count": len(emails_list), "emails": emails_list}

    except imaplib.IMAP4.error as e:
        return {"success": False, "error": f"IMAP Error: {str(e)}"}
    except Exception as e:
        return {"success": False, "error": f"Error: {str(e)}"}
    finally:
        if mail is not None:
            try:
                mail.close()
            except Exception:
                pass
            try:
                mail.logout()
            except Exception:
                pass
