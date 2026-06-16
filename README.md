# 🤖 Guest Post Agent — Telegram Bot on Railway (Zero paid APIs)

A complete guest post prospecting and client acquisition agent.
Message it from your phone, it does the work.

**No paid search or SEO APIs required.** Uses Playwright (headless Chromium) to
scrape Google, Ahrefs free checker, and Similarweb directly.

---

## What you need (and what it costs)

| Service | Cost | What for |
|---------|------|---------|
| Anthropic API | ~$5–15/mo depending on volume | Claude — keywords, pitches, client research |
| Telegram Bot | Free | Your interface |
| Google Sheets API | Free | Data storage |
| Gmail SMTP | Free | Sending emails |
| Playwright / Chromium | Free | Google search, DR/traffic scraping |
| Railway hosting | Free tier or ~$5/mo | Running the bot 24/7 |

---

## Project Structure

```
guest-post-agent/
├── bot.py                    # Entry point + message router
├── config.py                 # Env vars (no paid API keys needed)
├── requirements.txt
├── railway.toml              # Installs Chromium at build time
├── Procfile
├── handlers/
│   ├── prospect_handler.py   # "fitness 10" → keywords → search → qualify → Sheet
│   ├── rates_handler.py      # "email rates" → scrape write-for-us pages
│   ├── pitches_handler.py    # "draft pitches" → Claude writes emails
│   ├── send_handler.py       # "send top 10" → approval → Gmail
│   ├── clients_handler.py    # "find clients for fitness" + send offers
│   └── pdf_handler.py        # "send pdf fitness to email" → PDF + email
└── services/
    ├── claude_service.py     # Claude API — keywords, pitches, offers, PDF copy
    ├── seo_service.py        # FREE: scrapes Ahrefs checker + Similarweb
    ├── search_service.py     # FREE: Playwright Google search + contact scraping
    ├── sheets_service.py     # Google Sheets read/write
    ├── email_service.py      # SMTP/Gmail sending
    └── pdf_service.py        # PDF generation with reportlab
```

---

## Deploy to Railway (Step by Step)

### Step 1 — Create your Telegram Bot
1. Message `@BotFather` on Telegram
2. Send `/newbot`, follow prompts, copy the **token**

### Step 2 — Google Sheets setup
1. [Google Cloud Console](https://console.cloud.google.com) → New Project
2. Enable **Google Sheets API** + **Google Drive API**
3. Create a **Service Account** → Keys → Add Key → JSON → download
4. Create a blank Google Sheet, copy its ID from the URL
5. Share the sheet with your service account email (`...@...iam.gserviceaccount.com`)

### Step 3 — Gmail App Password
1. Gmail → Google Account → Security → 2-Step Verification (enable it)
2. Security → App Passwords → Mail → Generate
3. Copy the 16-character password

### Step 4 — Deploy on Railway
1. Push this folder to a GitHub repo
2. [railway.app](https://railway.app) → New Project → Deploy from GitHub repo
3. Railway auto-detects Python and runs the build command from `railway.toml`,
   which installs Playwright + Chromium automatically — nothing extra to do.
4. Go to **Variables** tab and add:

```
TELEGRAM_BOT_TOKEN     your_bot_token
ANTHROPIC_API_KEY      sk-ant-...
GOOGLE_SHEETS_CREDS_JSON  {"type":"service_account",...}   ← entire JSON, one line
SPREADSHEET_ID         your_sheet_id_from_url
SMTP_USER              you@gmail.com
SMTP_PASSWORD          your_16_char_app_password
```

5. Railway deploys automatically. Check **Logs** — you should see `Bot starting...`

---

## How to Use

Message your bot from Telegram:

| You say | What happens |
|---------|-------------|
| `fitness 10` | Generates 10 keywords, Playwright-searches Google, qualifies each site (DR, traffic, spam), saves to Sheet |
| `health 5` | Same for health niche, 5 keywords |
| `email rates` | Visits each site's write-for-us page, extracts pricing |
| `draft pitches` | Claude writes a personalised pitch per site |
| `send top 10` | Shows a preview, waits for your `yes`, then sends via Gmail |
| `find clients for fitness` | Claude searches for brands needing backlinks |
| `send offers to client batch 1` | Drafts + sends offer emails (waits for `yes`) |
| `send pdf fitness to client@x.com` | Generates a branded PDF + emails it |

---

## Configurable thresholds (Railway Variables)

| Variable | Default | Meaning |
|----------|---------|---------|
| `DR_MIN` | 25 | Min Domain Rating to qualify |
| `SPAM_MAX` | 5.0 | Max spam score % |
| `TRAFFIC_MIN` | 5000 | Min monthly visits |
| `TRAFFIC_PREMIUM` | 50000 | Traffic threshold for Premium tier |
| `CLIENT_MARGIN` | 1.5 | You charge clients 1.5× the site's price |

---

## Notes on scraping

- **Ahrefs free checker** has a rate limit — the bot waits between requests automatically.
  Running `fitness 10` may take 3–6 minutes to fully qualify all sites.
- **Similarweb** occasionally shows a CAPTCHA on cold requests. Railway's static IP
  helps but isn't guaranteed. If traffic data returns 0 frequently, consider setting
  `TRAFFIC_MIN=0` to disable that filter.
- **Google Search** uses a real Chromium browser with a realistic user agent.
  DuckDuckGo is the automatic fallback if Google blocks the request.
- All scraping is for research/SEO prospecting purposes only.
