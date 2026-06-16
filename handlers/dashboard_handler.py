"""
handlers/dashboard_handler.py
"status for" → bot asks niche → shows dashboard
"show prospects for" → bot asks niche → lists sites
"""
from telegram import Update
from telegram.ext import ContextTypes
from services.sheets_service import get_prospects


async def ask_status_niche(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["awaiting_status_niche"] = True
    await update.message.reply_text(
        "📊 Which niche would you like the status for?",
        parse_mode="Markdown"
    )


async def ask_prospects_niche(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["awaiting_prospects_niche"] = True
    await update.message.reply_text(
        "📋 Which niche would you like to see prospects for?",
        parse_mode="Markdown"
    )


async def ask_replies_niche(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["awaiting_replies_niche"] = True
    await update.message.reply_text(
        "📬 Which niche replies would you like to check?",
        parse_mode="Markdown"
    )


async def ask_followup_niche(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["awaiting_followup_niche"] = True
    await update.message.reply_text(
        "🔄 Which niche would you like to send follow-ups for?",
        parse_mode="Markdown"
    )


async def show_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("niche")
    context.user_data["awaiting_status_niche"] = False

    msg = await update.message.reply_text(
        f"📊 Loading *{niche}* dashboard…", parse_mode="Markdown"
    )

    try:
        prospects = get_prospects(niche)
    except Exception as e:
        await msg.edit_text(f"❌ Sheets error: {e}")
        return

    if not prospects:
        await msg.edit_text(
            f"⚠️ No data for *{niche}* yet. Run `{niche} 10` first.",
            parse_mode="Markdown"
        )
        return

    total         = len(prospects)
    premium       = sum(1 for p in prospects if p.get("Tier") == "premium")
    standard      = sum(1 for p in prospects if p.get("Tier") == "standard")
    has_email     = sum(1 for p in prospects if p.get("Email"))
    has_price     = sum(1 for p in prospects if p.get("Price"))
    has_pitch     = sum(1 for p in prospects if p.get("Pitch Subject"))
    pitch_sent    = sum(1 for p in prospects if p.get("Pitch Sent") == "Yes")
    total_traffic = sum(int(p.get("Traffic", 0) or 0) for p in prospects)
    avg_dr        = sum(int(p.get("DR", 0) or 0) for p in prospects) / max(total, 1)

    await msg.edit_text(
        f"📊 *{niche.title()} Status*\n\n"
        f"*Sites:*\n"
        f"• Total: {total} (⭐ {premium} premium · ✅ {standard} standard)\n"
        f"• Avg DR: {avg_dr:.0f}\n"
        f"• Total traffic: {total_traffic:,}/mo\n\n"
        f"*Outreach:*\n"
        f"• 📧 Emails found: {has_email}/{total}\n"
        f"• 💰 Prices scraped: {has_price}/{total}\n"
        f"• ✍️ Pitches drafted: {has_pitch}/{total}\n"
        f"• 📤 Pitches sent: {pitch_sent}/{total}\n\n"
        f"*Next:* {_next_step(pitch_sent, has_pitch, has_price, niche)}",
        parse_mode="Markdown"
    )


async def show_prospects(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("niche")
    context.user_data["awaiting_prospects_niche"] = False

    msg = await update.message.reply_text(
        f"📋 Loading *{niche}* prospects…", parse_mode="Markdown"
    )

    try:
        prospects = get_prospects(niche)
    except Exception as e:
        await msg.edit_text(f"❌ Sheets error: {e}")
        return

    if not prospects:
        await msg.edit_text(
            f"⚠️ No prospects for *{niche}* yet. Run `{niche} 10` first.",
            parse_mode="Markdown"
        )
        return

    premium  = [p for p in prospects if p.get("Tier") == "premium"]
    standard = [p for p in prospects if p.get("Tier") == "standard"]

    lines = [f"⭐ *Premium ({len(premium)} sites):*"]
    for p in premium[:5]:
        lines.append(
            f"• {p.get('Site Name','?')} — DR {p.get('DR','?')} — "
            f"{int(p.get('Traffic',0) or 0):,}/mo"
        )
    lines.append(f"\n✅ *Standard ({len(standard)} sites):*")
    for p in standard[:8]:
        lines.append(
            f"• {p.get('Site Name','?')} — DR {p.get('DR','?')} — "
            f"{int(p.get('Traffic',0) or 0):,}/mo"
        )
    if len(prospects) > 13:
        lines.append(f"\n_…and {len(prospects)-13} more in your Sheet_")

    await msg.edit_text(
        f"📋 *{niche.title()} Prospects ({total} total):*\n\n".replace(
            "{total}", str(len(prospects))
        ) + "\n".join(lines),
        parse_mode="Markdown"
    )


def _next_step(pitch_sent, has_pitch, has_price, niche) -> str:
    if pitch_sent > 0:
        return f"`check replies` → type `{niche}`"
    if has_pitch > 0:
        return "Waiting for your `yes` to send pitches"
    if has_price > 0:
        return "Pitches are being drafted automatically"
    return f"Run `{niche} 10` to start"
