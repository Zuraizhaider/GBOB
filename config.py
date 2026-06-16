"""
Configuration — all secrets from Railway environment variables.
This version requires NO paid search or SEO APIs.
"""
import os

# ── Telegram ──────────────────────────────────────────────
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]

# ── Anthropic (Claude) — the only required paid service ───
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]

# ── Google Sheets ─────────────────────────────────────────
GOOGLE_SHEETS_CREDS_JSON = os.environ["GOOGLE_SHEETS_CREDS_JSON"]  # full JSON as one line
SPREADSHEET_ID           = os.environ["SPREADSHEET_ID"]

# ── Email sending ─────────────────────────────────────────
SMTP_HOST     = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT     = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER     = os.environ["SMTP_USER"]
SMTP_PASSWORD = os.environ["SMTP_PASSWORD"]   # use Gmail App Password, not main password
FROM_EMAIL    = os.getenv("FROM_EMAIL", SMTP_USER)

# ── Qualification thresholds ──────────────────────────────
DR_MIN          = int(os.getenv("DR_MIN", "25"))
SPAM_MAX        = float(os.getenv("SPAM_MAX", "5.0"))
TRAFFIC_MIN     = int(os.getenv("TRAFFIC_MIN", "5000"))
TRAFFIC_PREMIUM = int(os.getenv("TRAFFIC_PREMIUM", "50000"))

# ── Business margins ──────────────────────────────────────
CLIENT_MARGIN = float(os.getenv("CLIENT_MARGIN", "1.5"))   # charge client 1.5× site price

# ── Bot name ──────────────────────────────────────────────
BOT_NAME = os.getenv("BOT_NAME", "Guest Post Agent")
