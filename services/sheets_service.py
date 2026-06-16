"""
services/sheets_service.py
Read and write prospect data to Google Sheets using service account credentials.
"""
import json
import gspread
from google.oauth2.service_account import Credentials
from config import GOOGLE_SHEETS_CREDS_JSON, SPREADSHEET_ID

SCOPES = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

HEADERS = [
    "Niche", "Site Name", "URL", "DR", "PA", "Traffic", "Spam Score",
    "Tier", "Email", "Twitter", "LinkedIn",
    "Price", "Client Price",
    "Pitch Subject", "Pitch Body", "Pitch Sent", "Reply"
]


def _get_client():
    creds_dict = json.loads(GOOGLE_SHEETS_CREDS_JSON)
    creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    return gspread.authorize(creds)


def _get_or_create_sheet(gc, niche: str):
    ss = gc.open_by_key(SPREADSHEET_ID)
    titles = [ws.title for ws in ss.worksheets()]
    if niche not in titles:
        ws = ss.add_worksheet(title=niche, rows=500, cols=len(HEADERS))
        ws.append_row(HEADERS)
    else:
        ws = ss.worksheet(niche)
    return ws


def append_prospects(niche: str, prospects: list[dict]) -> int:
    """Append qualified prospects to the niche sheet. Returns count added."""
    gc = _get_client()
    ws = _get_or_create_sheet(gc, niche)
    rows = []
    for p in prospects:
        rows.append([
            niche,
            p.get("name", ""),
            p.get("url", ""),
            p.get("dr", ""),
            p.get("pa", ""),
            p.get("traffic", ""),
            p.get("spam_score", ""),
            p.get("tier", ""),
            p.get("email", ""),
            p.get("twitter", ""),
            p.get("linkedin", ""),
            p.get("price", ""),
            p.get("client_price", ""),
            "",  # Pitch Subject
            "",  # Pitch Body
            "No",  # Pitch Sent
            "",  # Reply
        ])
    if rows:
        ws.append_rows(rows)
    return len(rows)


def get_prospects(niche: str, limit: int = 100) -> list[dict]:
    """Read all prospects for a niche."""
    gc = _get_client()
    ws = _get_or_create_sheet(gc, niche)
    records = ws.get_all_records()
    return records[:limit]


def update_pricing(niche: str, url: str, price: float):
    """Update the price for a specific site."""
    gc = _get_client()
    ws = _get_or_create_sheet(gc, niche)
    records = ws.get_all_records()
    for i, row in enumerate(records, start=2):  # row 1 = header
        if row.get("URL") == url:
            price_col = HEADERS.index("Price") + 1
            client_col = HEADERS.index("Client Price") + 1
            from config import CLIENT_MARGIN
            ws.update_cell(i, price_col, price)
            ws.update_cell(i, client_col, round(price * CLIENT_MARGIN, 2))
            break


def update_pitch(niche: str, url: str, subject: str, body: str):
    """Store a drafted pitch in the sheet."""
    gc = _get_client()
    ws = _get_or_create_sheet(gc, niche)
    records = ws.get_all_records()
    for i, row in enumerate(records, start=2):
        if row.get("URL") == url:
            subj_col = HEADERS.index("Pitch Subject") + 1
            body_col = HEADERS.index("Pitch Body") + 1
            ws.update_cell(i, subj_col, subject)
            ws.update_cell(i, body_col, body)
            break


def mark_pitch_sent(niche: str, url: str):
    gc = _get_client()
    ws = _get_or_create_sheet(gc, niche)
    records = ws.get_all_records()
    for i, row in enumerate(records, start=2):
        if row.get("URL") == url:
            sent_col = HEADERS.index("Pitch Sent") + 1
            ws.update_cell(i, sent_col, "Yes")
            break
