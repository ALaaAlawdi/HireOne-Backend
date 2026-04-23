import requests
from django.conf import settings
from django.core.mail import  EmailMultiAlternatives
from django.conf import settings
from apps.core.logger import setup_logger
import imaplib
import email
from email.header import decode_header
from django.conf import settings



logger = setup_logger(__name__)


def create_email_account(email: str , password:str ) -> bool:
    """
    Create an email account using cPanel API.
    """
    try:
        payload = {
            "email": email,
            "password": password,
            "domain": settings.DOMAIN_NAME,
            "quota": 0  # Set to 0 for unlimited quota
        }
        
        headers = {
            "Authorization": f"cpanel {settings.CPANEL_USERNAME}:{settings.CPANEL_API_TOKEN}"
        }

        response = requests.post(settings.CPANEL_URL, json=payload, headers=headers)
        
        if response.status_code == 200:
            logger.info(f"Email account created successfully: {email}")
            return True
        else:
            logger.error(f"Failed to create email account: {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error creating email account: {str(e)}")
        return False
    


def send_email_with_attachment(subject, message, recipient_list, file_path, from_email=None):
    """
    Send email with file attachment.
    
    Args:
        subject: Email subject
        message: Email body
        recipient_list: List of recipient emails
        file_path: Path to attachment file
        from_email: Sender email (optional)
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        from_email = from_email or settings.DEFAULT_FROM_EMAIL
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=message,
            from_email=from_email,
            to=recipient_list
        )
        
        email.attach_file(file_path)
        email.send(fail_silently=False)
        
        logger.info(f"Email with attachment sent to {recipient_list}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send email with attachment: {str(e)}")
        return False



def fetch_last_five_emails():
    """
    Fetch the last 5 emails from the inbox using IMAP
    Returns a list of email dictionaries with subject, from, date, and body
    """
    try:
        # connect to server
        imap_host = settings.IMAP_HOST  
        imap_port = settings.IMAP_PORT  
        email_user = settings.EMAIL_HOST_USER  
        email_password = settings.EMAIL_HOST_PASSWORD  
        
        # create coonnect with ssl
        mail = imaplib.IMAP4_SSL(imap_host, imap_port)
        
        # login
        mail.login(email_user, email_password)
        
        # inbox message
        mail.select("INBOX")
        
        # get all message
        status, messages = mail.search(None, "ALL")
        print(messages)
        if status != "OK":
            return {"success": False, "error": "Failed to search emails"}
        
        # get the mssages
        email_ids = messages[0].split()
        
        # take the five last message
        last_five_ids = email_ids[-5:] if len(email_ids) >= 5 else email_ids
        
        emails_list = []
        
        # read the mssages
        for email_id in reversed(last_five_ids):  # عكس الترتيب للحصول على الأحدث أولاً
            status, msg_data = mail.fetch(email_id, "(RFC822)")
            
            if status != "OK":
                continue
            
            #  discover the mssage
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
            
                    subject = decode_header(msg["Subject"])[0][0]
                    if isinstance(subject, bytes):
                        subject = subject.decode()
                    
                    from_email = msg.get("From")
                                       
                    date = msg.get("Date")
                    
                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            content_type = part.get_content_type()
                            content_disposition = str(part.get("Content-Disposition"))
                            
                            if content_type == "text/plain" and "attachment" not in content_disposition:
                                try:
                                    body = part.get_payload(decode=True).decode()
                                    break
                                except:
                                    pass
                    else:
                        try:
                            body = msg.get_payload(decode=True).decode()
                        except:
                            body = str(msg.get_payload())
                    
                    emails_list.append({
                        "id": email_id.decode(),
                        "subject": subject,
                        "from": from_email,
                        "date": date,
                        "body": body
                    })
        
       
        mail.close()
        mail.logout()
        
        return {
            "success": True,
            "count": len(emails_list),
            "emails": emails_list
        }
        
    except imaplib.IMAP4.error as e:
        return {"success": False, "error": f"IMAP Error: {str(e)}"}
    except Exception as e:
        return {"success": False, "error": f"Error: {str(e)}"}


def fetch_linkedin_verification_code(imap_email: str, imap_password: str) -> str | None:
    """
    Connect to the domain IMAP inbox with per-user credentials and return the
    6-digit LinkedIn verification PIN from the most recent matching email.
    Returns None if no code is found or on any connection error.
    """
    import re

    try:
        mail = imaplib.IMAP4_SSL(settings.IMAP_HOST, int(settings.IMAP_PORT))
        mail.login(imap_email, imap_password)
        mail.select("INBOX")

        _, messages = mail.search(None, "FROM", '"linkedin"')
        ids = messages[0].split()

        for eid in reversed(ids[-10:]):
            _, data = mail.fetch(eid, "(RFC822)")
            for part in data:
                if not isinstance(part, tuple):
                    continue
                msg = email.message_from_bytes(part[1])
                body = ""
                if msg.is_multipart():
                    for mp in msg.walk():
                        if mp.get_content_type() == "text/plain":
                            try:
                                body = mp.get_payload(decode=True).decode(errors="ignore")
                            except Exception:
                                pass
                            break
                else:
                    try:
                        body = msg.get_payload(decode=True).decode(errors="ignore")
                    except Exception:
                        body = str(msg.get_payload())

                match = re.search(r'\b(\d{6})\b', body)
                if match:
                    mail.close()
                    mail.logout()
                    logger.info(f"LinkedIn verification code found in inbox for {imap_email}")
                    return match.group(1)

        mail.close()
        mail.logout()
        logger.warning(f"No LinkedIn verification code found in inbox for {imap_email}")

    except imaplib.IMAP4.error as e:
        logger.error(f"IMAP error fetching LinkedIn code for {imap_email}: {e}")
    except Exception as e:
        logger.error(f"Unexpected error fetching LinkedIn code for {imap_email}: {e}")

    return None
