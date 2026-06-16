"""
handlers/pitches_handler.py
"draft pitches" → Claude writes personalized pitch per site → stores in Sheet
"""
import asyncio
from telegram import Update
from telegram.ext import ContextTypes
from services.claude_service import draft_pitch
from services.sheets_service import get_prospects, update_pitch


async def pitches_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("niche")
    if not niche:
        await update.message.reply_text(
            "⚠️ No active niche. Send `fitness 10` first.",
            parse_mode="Markdown"
        )
        return

    msg = await update.message.reply_text(
        f"✍️ Drafting personalized pitches for *{niche}* sites…",
        parse_mode="Markdown"
    )

    try:
        prospects = get_prospects(niche)
    except Exception as e:
        await msg.edit_text(f"❌ Sheets error: {e}")
        return

    if not prospects:
        await msg.edit_text("⚠️ No prospects found in sheet.")
        return

    drafted = 0
    failed = 0

    for site in prospects:
        url = site.get("URL", "")
        name = site.get("Site Name", url)
        price = site.get("Price")
        traffic = int(site.get("Traffic") or 0)
        try:
            pitch = draft_pitch(
                site_name=name,
                site_url=url,
                niche=niche,
                site_price=float(price) if price else None,
                traffic=traffic,
            )
            update_pitch(niche, url, pitch["subject"], pitch["body"])
            drafted += 1
        except Exception:
            failed += 1

    await msg.edit_text(
        f"✅ *Pitches drafted!*\n\n"
        f"• Drafted: {drafted} emails\n"
        f"• Failed: {failed}\n\n"
        f"Say *`send top 10`* to review and send the top 10 pitches.",
        parse_mode="Markdown"
    )
