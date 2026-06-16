"""
handlers/send_handler.py
Handles yes/rewrite for all pending email actions:
- send_pitches: pitch emails to sites
- send_offers: client offer emails
- send_site_replies: replies to site emails
- send_client_replies: site list emails to interested clients
- send_social_client: site list to Instagram/Twitter client
"""
from telegram import Update
from telegram.ext import ContextTypes
from services.email_service import send_email
from services.sheets_service import mark_pitch_sent, update_pitch
from services.claude_service import draft_pitch, draft_client_offer


async def handle_yes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    action = context.user_data.get("pending_action", "")

    if action == "send_pitches":
        await _send_pitches(update, context)
    elif action == "send_offers":
        await _send_offers(update, context)
    elif action == "send_site_replies":
        await _send_site_replies(update, context)
    elif action == "send_client_replies":
        await _send_client_replies(update, context)
    elif action == "send_social_client":
        await _send_social_client(update, context)
    else:
        await update.message.reply_text(
            "Nothing pending to send. Start with your niche like: fitness 10"
        )


async def handle_rewrite(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text   = update.message.text.strip().lower()
    action = context.user_data.get("pending_action", "")
    niche  = context.user_data.get("niche", "")

    instruction = text.replace("rewrite", "").strip()

    if action == "send_pitches":
        pitches = context.user_data.get("pending_pitches", [])
        if not pitches:
            await update.message.reply_text("No pitches to rewrite.")
            return

        msg = await update.message.reply_text("Rewriting pitch email...")
        try:
            first = pitches[0]
            new_pitch = draft_pitch(
                site_name=first.get("name", ""),
                site_url=first.get("url", ""),
                niche=niche,
                extra_instruction=instruction,
            )
            pitches[0]["subject"] = new_pitch["subject"]
            pitches[0]["body"]    = new_pitch["body"]
            context.user_data["pending_pitches"] = pitches

            await msg.edit_text(
                "Rewritten preview:\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                "To: " + first.get("to", "") + "\n"
                "Subject: " + new_pitch["subject"] + "\n"
                + new_pitch["body"][:200] + "...\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "Reply yes to send all or rewrite again."
            )
        except Exception as e:
            await msg.edit_text("Rewrite failed: " + str(e)[:100])

    elif action == "send_offers":
        offers = context.user_data.get("pending_offers", [])
        if not offers:
            await update.message.reply_text("No offers to rewrite.")
            return

        msg = await update.message.reply_text("Rewriting offer email...")
        try:
            from services.sheets_service import get_prospects
            first      = offers[0]
            site_samples = get_prospects(niche, limit=4)
            new_offer  = draft_client_offer(
                client_name=first.get("name", "there"),
                niche=niche,
                site_samples=site_samples,
                extra_instruction=instruction,
            )
            offers[0]["subject"] = new_offer["subject"]
            offers[0]["body"]    = new_offer["body"]
            context.user_data["pending_offers"] = offers

            await msg.edit_text(
                "Rewritten preview:\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                "To: " + first.get("to", "") + "\n"
                "Subject: " + new_offer["subject"] + "\n"
                + new_offer["body"][:200] + "...\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "Reply yes to send all or rewrite again."
            )
        except Exception as e:
            await msg.edit_text("Rewrite failed: " + str(e)[:100])
    else:
        await update.message.reply_text(
            "Nothing to rewrite right now."
        )


async def _send_pitches(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pitches = context.user_data.get("pending_pitches", [])
    niche   = context.user_data.get("niche", "")

    if not pitches:
        await update.message.reply_text("No pitches ready.")
        return

    msg   = await update.message.reply_text(
        "Sending " + str(len(pitches)) + " pitch emails..."
    )
    sent  = 0
    failed = 0

    for p in pitches:
        to = p.get("to", "")
        if not to:
            failed += 1
            continue
        ok = send_email(to=to, subject=p["subject"], body=p["body"])
        if ok:
            sent += 1
            try:
                mark_pitch_sent(niche, p.get("url", ""))
                update_pitch(niche, p.get("url", ""), p["subject"], p["body"])
            except Exception:
                pass
        else:
            failed += 1

    context.user_data.pop("pending_pitches", None)
    context.user_data.pop("pending_action", None)

    await msg.edit_text(
        "Pitch emails sent!\n\n"
        "Sent: " + str(sent) + "\n"
        "Failed: " + str(failed) + "\n\n"
        "Now waiting for site replies.\n"
        "When ready: check replies " + niche
    )


async def _send_offers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    offers = context.user_data.get("pending_offers", [])
    niche  = context.user_data.get("niche", "")

    if not offers:
        await update.message.reply_text("No offers ready.")
        return

    msg   = await update.message.reply_text(
        "Sending " + str(len(offers)) + " client offers..."
    )
    sent  = 0
    failed = 0

    for o in offers:
        to = o.get("to", "")
        if not to:
            failed += 1
            continue
        ok = send_email(to=to, subject=o["subject"], body=o["body"])
        if ok:
            sent += 1
        else:
            failed += 1

    context.user_data.pop("pending_offers", None)
    context.user_data.pop("pending_action", None)

    await msg.edit_text(
        "Client offers sent!\n\n"
        "Sent: " + str(sent) + "\n"
        "Failed: " + str(failed) + "\n\n"
        "Waiting for client replies.\n"
        "When ready: check replies " + niche
    )


async def _send_site_replies(update: Update, context: ContextTypes.DEFAULT_TYPE):
    emails = context.user_data.get("pending_site_replies", [])

    if not emails:
        await update.message.reply_text("No site replies ready.")
        return

    msg  = await update.message.reply_text(
        "Sending " + str(len(emails)) + " replies to sites..."
    )
    sent = 0
    failed = 0

    for e in emails:
        ok = send_email(to=e["to"], subject=e["subject"], body=e["body"])
        if ok:
            sent += 1
        else:
            failed += 1

    context.user_data.pop("pending_site_replies", None)
    context.user_data.pop("pending_action", None)

    await msg.edit_text(
        "Site replies sent!\n"
        "Sent: " + str(sent) + " | Failed: " + str(failed) + "\n\n"
        "Negotiation with sites is now automatic.\n"
        "You will be notified when rates are confirmed."
    )


async def _send_client_replies(update: Update, context: ContextTypes.DEFAULT_TYPE):
    emails = context.user_data.get("pending_client_replies", [])
    niche  = context.user_data.get("niche", "")

    if not emails:
        await update.message.reply_text("No client replies ready.")
        return

    msg  = await update.message.reply_text(
        "Sending site lists to " + str(len(emails)) + " interested clients..."
    )
    sent = 0
    failed = 0

    for e in emails:
        ok = send_email(to=e["to"], subject=e["subject"], body=e["body"])
        if ok:
            sent += 1
        else:
            failed += 1

    context.user_data.pop("pending_client_replies", None)
    context.user_data.pop("pending_action", None)

    await msg.edit_text(
        "Site list emails sent!\n"
        "Sent: " + str(sent) + " | Failed: " + str(failed) + "\n\n"
        "Client negotiation is now fully automatic.\n"
        "You will be notified here when a deal closes."
    )


async def _send_social_client(update: Update, context: ContextTypes.DEFAULT_TYPE):
    email_data = context.user_data.get("social_client_email", {})

    if not email_data:
        await update.message.reply_text("No email ready.")
        return

    msg = await update.message.reply_text(
        "Sending site list to " + email_data.get("name", "client") + "..."
    )

    ok = send_email(
        to=email_data["to"],
        subject=email_data["subject"],
        body=email_data["body"],
    )

    context.user_data.pop("social_client_email", None)
    context.user_data.pop("pending_action", None)

    if ok:
        await msg.edit_text(
            "Site list sent to " + email_data.get("to", "") + "\n\n"
            "Client negotiation is now automatic.\n"
            "You will be notified when deal closes."
        )
    else:
        await msg.edit_text(
            "Send failed. Check Gmail SMTP settings in Railway."
        )
