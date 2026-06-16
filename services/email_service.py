"""
services/email_service.py
Send emails via SMTP (Gmail or any provider).
Also handles PDF attachments.
"""
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from pathlib import Path
from config import SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, FROM_EMAIL


def send_email(
    to: str,
    subject: str,
    body: str,
    attachment_path: str | None = None,
) -> bool:
    """
    Send a plain-text email. Optionally attach a PDF.
    Returns True on success.
    """
    msg = MIMEMultipart()
    msg["From"] = FROM_EMAIL
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    if attachment_path:
        path = Path(attachment_path)
        if path.exists():
            with open(path, "rb") as f:
                part = MIMEApplication(f.read(), Name=path.name)
            part["Content-Disposition"] = f'attachment; filename="{path.name}"'
            msg.attach(part)

    ctx = ssl.create_default_context()
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls(context=ctx)
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(FROM_EMAIL, to, msg.as_string())
        return True
    except Exception as e:
        print(f"[email_service] Error sending to {to}: {e}")
        return False


def send_batch(emails: list[dict], dry_run: bool = False) -> list[dict]:
    """
    Send a batch of emails.
    Each dict: {to, subject, body, attachment_path (optional)}
    Returns list with 'sent' key added.
    """
    results = []
    for email in emails:
        if dry_run:
            email["sent"] = False
            email["dry_run"] = True
        else:
            ok = send_email(
                to=email["to"],
                subject=email["subject"],
                body=email["body"],
                attachment_path=email.get("attachment_path"),
            )
            email["sent"] = ok
        results.append(email)
    return results
