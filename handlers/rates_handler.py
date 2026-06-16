"""
handlers/rates_handler.py
"email rates" → scrape write-for-us pages → add pricing column to Sheet
"""
import asyncio
from telegram import Update
from telegram.ext import ContextTypes
from services.search_service import scrape_write_for_us_price
from services.sheets_service import get_prospects, update_pricing
from config import CLIENT_MARGIN


async def rates_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("niche")
    if not niche:
        await update.message.reply_text(
            "⚠️ No active niche. Send `fitness 10` first to find prospects.",
            parse_mode="Markdown"
        )
        return

    msg = await update.message.reply_text(
        f"💰 Scraping write-for-us pages for *{niche}* prospects…",
        parse_mode="Markdown"
    )

    # Load prospects from Sheet
    try:
        prospects = get_prospects(niche)
    except Exception as e:
        await msg.edit_text(f"❌ Sheets error: {e}")
        return

    if not prospects:
        await msg.edit_text(
            "⚠️ No prospects in sheet. Run a niche search first.",
            parse_mode="Markdown"
        )
        return

    found_prices = 0
    semaphore = asyncio.Semaphore(5)

    async def fetch_price(site: dict):
        nonlocal found_prices
        url = site.get("URL", "")
        if not url:
            return
        async with semaphore:
            price = await scrape_write_for_us_price(url)
        if price:
            try:
                update_pricing(niche, url, price)
                found_prices += 1
            except Exception:
                pass

    await asyncio.gather(*[fetch_price(s) for s in prospects])

    await msg.edit_text(
        f"✅ *Pricing scraped!*\n\n"
        f"• Sites with prices found: {found_prices} / {len(prospects)}\n"
        f"• Client prices auto-set at {CLIENT_MARGIN:.0%} margin\n"
        f"• Sheet updated with Price + Client Price columns\n\n"
        f"Say *`draft pitches`* to generate personalized emails.",
        parse_mode="Markdown"
    )
