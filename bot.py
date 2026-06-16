"""
Guest Post Agent v5 - Complete flow.
All emails sent from your Gmail automatically.
"""
import logging
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes,
)
from handlers.prospect_handler import prospect_handler
from handlers.send_handler import handle_yes, handle_rewrite
from handlers.gmail_handler import (
    check_site_replies_handler,
    check_client_replies_handler,
    run_negotiation_check,
)
from handlers.clients_handler import (
    clients_handler,
    handle_instagram_client,
)
from handlers.dashboard_handler import (
    ask_status_niche,
    ask_prospects_niche,
    show_status,
    show_prospects,
)
from handlers.pdf_handler import pdf_handler
from handlers.chat_handler import chat_handler
from config import BOT_TOKEN, BOT_NAME

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.effective_user.first_name or "there"
    context.bot_data["owner_chat_id"] = update.effective_chat.id
    await update.message.reply_text(
        "Hey " + name + "! Guest Post Agent ready.\n\n"
        "Start with your niche and keyword count.\n"
        "Example: fitness 10 or travel 5"
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Commands:\n\n"
        "fitness 10 — find sites + draft pitches\n"
        "yes — send emails\n"
        "rewrite — rewrite preview email\n\n"
        "find clients fitness — find buyers\n"
        "check replies fitness — scan Gmail\n\n"
        "status for — niche dashboard\n"
        "show prospects for — list sites\n\n"
        "instagram client [name] replied email is [email]\n"
        "— send site list to social client\n\n"
        "/status — check API keys"
    )


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from config import ANTHROPIC_API_KEY, SMTP_USER
    anthropic = "Ready" if ANTHROPIC_API_KEY else "Missing ANTHROPIC_API_KEY"
    smtp      = "Ready — " + SMTP_USER if SMTP_USER else "Missing SMTP_USER"
    await update.message.reply_text(
        "Agent Status:\n\n"
        "Anthropic: " + anthropic + "\n"
        "Gmail: " + smtp
    )


async def route_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text  = update.message.text.strip()
    lower = text.lower()
    state = context.user_data.get("video_state", "idle")

    context.bot_data["owner_chat_id"] = update.effective_chat.id

    # Awaiting niche input
    if context.user_data.get("awaiting_niche"):
        parts = lower.split()
        if len(parts) == 2 and parts[1].isdigit():
            context.user_data["niche"]         = parts[0]
            context.user_data["keyword_count"] = int(parts[1])
            await prospect_handler(update, context)
        else:
            await update.message.reply_text(
                "Type like this: fitness 10 or travel 5"
            )
        return

    # Awaiting status niche
    if context.user_data.get("awaiting_status_niche"):
        context.user_data["niche"] = lower.strip()
        await show_status(update, context)
        return

    # Awaiting prospects niche
    if context.user_data.get("awaiting_prospects_niche"):
        context.user_data["niche"] = lower.strip()
        await show_prospects(update, context)
        return

    # Yes — send pending emails
    if lower in ["yes", "send", "confirm", "go", "ok send"]:
        await handle_yes(update, context)
        return

    # No / cancel
    if lower in ["no", "cancel", "stop"]:
        for key in ["pending_pitches", "pending_offers",
                    "pending_site_replies", "pending_client_replies",
                    "pending_action", "social_client_email"]:
            context.user_data.pop(key, None)
        await update.message.reply_text("Cancelled. Nothing sent.")
        return

    # Rewrite
    if lower.startswith("rewrite"):
        await handle_rewrite(update, context)
        return

    # [niche] [number] — main trigger
    parts = lower.split()
    if len(parts) == 2 and parts[1].isdigit():
        context.user_data["niche"]         = parts[0]
        context.user_data["keyword_count"] = int(parts[1])
        await prospect_handler(update, context)
        return

    # Find clients for niche
    if lower.startswith("find clients"):
        niche = lower.replace("find clients", "").strip()
        if niche:
            context.user_data["niche"] = niche
        await clients_handler(update, context)
        return

    # Check replies for niche
    if lower.startswith("check replies"):
        niche = lower.replace("check replies", "").strip()
        if niche:
            context.user_data["niche"] = niche
        # Check both site and client replies
        await check_site_replies_handler(update, context)
        await check_client_replies_handler(update, context)
        return

    # Instagram/Twitter client replied
    if any(w in lower for w in ["instagram client", "twitter client"]) and "replied" in lower:
        await handle_instagram_client(update, context)
        return

    # Status for niche
    if lower == "status for":
        await ask_status_niche(update, context)
        return

    # Show prospects for niche
    if lower == "show prospects for":
        await ask_prospects_niche(update, context)
        return

    # Send rates PDF (kept for backwards compatibility)
    if lower.startswith("send rates pdf of") or lower.startswith("send list"):
        niche = lower.split("of")[-1].strip() if "of" in lower else lower.split("list")[-1].strip()
        if niche:
            context.user_data["pdf_niche"] = niche
            context.user_data["niche"]     = niche
        await pdf_handler(update, context)
        return

    # Free chat — everything else
    await chat_handler(update, context)


async def negotiation_job(context):
    chat_id = context.bot_data.get("owner_chat_id")
    if chat_id:
        await run_negotiation_check(context.bot, chat_id)


def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, route_message))
    if app.job_queue:
        app.job_queue.run_repeating(negotiation_job, interval=1800, first=60)
    logger.info("Guest Post Agent v5 starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
