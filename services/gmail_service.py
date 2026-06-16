"""
services/gmail_service.py
Reads Gmail inbox via IMAP — no OAuth needed.
Uses same App Password already in Railway variables.
"""
import imaplib
import email
import re
from email.header import decode_header
from datetime import datetime, timedelta
from config import SMTP_USER, SMTP_PASSWORD


def _connect():
    mail = imaplib.IMAP4_SSL("imap.gmail.com")
    mail.login(SMTP_USER, SMTP_PASSWORD)
    return mail


def get_replies_from_sites(site_emails: list[str], days_back: int = 14) -> list[dict]:
    """
    Scan inbox for replies from site email addresses.
    Returns list of {from, subject, body, price_found, date}
    """
    results = []
    try:
        mail = _connect()
        mail.select("inbox")

        since = (datetime.now() - timedelta(days=days_back)).strftime("%d-%b-%Y")
        _, messages = mail.search(None, f'(SINCE {since})')

        email_ids = messages[0].split()
        for eid in email_ids[-50:]:  # last 50 emails
            _, msg_data = mail.fetch(eid, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1])

            sender = msg.get("From", "")
            subject_raw = msg.get("Subject", "")
            subject = _decode_header_str(subject_raw)
            date = msg.get("Date", "")

            # Check if sender matches any of our site emails
            matched = any(
                se.lower() in sender.lower()
                for se in site_emails if se
            )
            if not matched:
                continue

            body = _get_body(msg)
            price = _extract_price(body)

            results.append({
                "from": sender,
                "subject": subject,
                "body": body[:500],
                "price_found": price,
                "date": date,
            })

        mail.logout()
    except Exception as e:
        print(f"[gmail_service] Error: {e}")

    return results


def get_client_replies(days_back: int = 14) -> list[dict]:
    """
    Scan inbox for any replies mentioning guest post / backlink keywords.
    Returns list of {from, subject, body, interested, date}
    """
    results = []
    keywords = ["guest post", "backlink", "placement", "link building",
                "interested", "yes", "send the list", "pricing"]
    try:
        mail = _connect()
        mail.select("inbox")

        since = (datetime.now() - timedelta(days=days_back)).strftime("%d-%b-%Y")
        _, messages = mail.search(None, f'(SINCE {since})')

        email_ids = messages[0].split()
        for eid in email_ids[-100:]:
            _, msg_data = mail.fetch(eid, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1])

            sender = msg.get("From", "")
            subject_raw = msg.get("Subject", "")
            subject = _decode_header_str(subject_raw)
            date = msg.get("Date", "")
            body = _get_body(msg)
            body_lower = body.lower()

            # Check if email contains relevant keywords
            if not any(kw in body_lower for kw in keywords):
                continue

            interested = any(w in body_lower for w in
                           ["yes", "interested", "send", "proceed", "sounds good", "let's do"])

            results.append({
                "from": sender,
                "subject": subject,
                "body": body[:500],
                "interested": interested,
                "date": date,
            })

        mail.logout()
    except Exception as e:
        print(f"[gmail_service] Error: {e}")

    return results


def get_unsent_followup_sites(site_emails: list[str], days_sent: int = 7) -> list[str]:
    """
    Find site emails we pitched more than [days_sent] days ago with no reply.
    Returns list of email addresses needing follow-up.
    """
    replied = set()
    try:
        mail = _connect()
        mail.select("inbox")

        since = (datetime.now() - timedelta(days=days_sent)).strftime("%d-%b-%Y")
        _, messages = mail.search(None, f'(SINCE {since})')

        for eid in messages[0].split():
            _, msg_data = mail.fetch(eid, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1])
            sender = msg.get("From", "")
            for se in site_emails:
                if se and se.lower() in sender.lower():
                    replied.add(se.lower())

        mail.logout()
    except Exception as e:
        print(f"[gmail_service] Error: {e}")

    return [e for e in site_emails if e and e.lower() not in replied]


def _get_body(msg) -> str:
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                try:
                    body += part.get_payload(decode=True).decode("utf-8", errors="ignore")
                except Exception:
                    pass
    else:
        try:
            body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
        except Exception:
            pass
    return body


def _extract_price(text: str) -> float | None:
    prices = re.findall(r"\$\s*(\d+(?:\.\d{2})?)", text)
    candidates = [float(p) for p in prices if 20 <= float(p) <= 2000]
    if candidates:
        return sorted(candidates)[len(candidates) // 2]
    return None


def _decode_header_str(raw: str) -> str:
    try:
        parts = decode_header(raw)
        decoded = ""
        for part, enc in parts:
            if isinstance(part, bytes):
                decoded += part.decode(enc or "utf-8", errors="ignore")
            else:
                decoded += part
        return decoded
    except Exception:
        return raw
