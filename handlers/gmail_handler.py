"""
handlers/gmail_handler.py
Handles check replies for both sites and clients.
Bot negotiates with BOTH sites (price down) and clients (price up).
"""
from telegram import Update
from telegram.ext import ContextTypes
from services.gmail_service import get_replies_from_sites, get_client_replies
from services.sheets_service import get_prospects, update_pricing
from services.email_service import send_email
from services.claude_service import (
    draft_reply_to_site,
    draft_client_price_email,
    draft_negotiation_reply,
)
from services.pricing_service import calculate_client_price, calculate_discount_price
from config import CLIENT_MARGIN


# Track negotiation state
site_negotiation  = {}   # {site_email: {step, quoted_price, site_name}}
client_negotiation = {}  # {client_email: {step, original_price, site_name, client_name}}


async def check_site_replies_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("niche")
    if not niche:
        await update.message.reply_text(
            "Which niche? Tell me like: check replies fitness"
        )
        return

    msg = await update.message.reply_text(
        "Scanning Gmail for " + niche + " site replies..."
    )

    try:
        prospects  = get_prospects(niche)
        site_emails = [p.get("Email", "") for p in prospects if p.get("Email")]
        replies    = get_replies_from_sites(site_emails)
    except Exception as e:
        await msg.edit_text("Error: " + str(e)[:100])
        return

    if not replies:
        await msg.edit_text(
            "No replies from " + niche + " sites yet.\n"
            "Try again in a few days or send follow-ups."
        )
        return

    # Process each reply
    emails_to_send = []

    for reply in replies:
        sender       = reply.get("from", "")
        price_found  = reply.get("price_found")
        body         = reply.get("body", "")
        site_name    = sender.split("<")[0].strip()

        if price_found:
            # Site quoted a price — negotiate it DOWN
            state = site_negotiation.get(sender, {"step": 0})
            step  = state.get("step", 0)

            if step == 0:
                # First response — try to negotiate 15% down
                target_price = round(price_found * 0.85, 2)
                neg_body = (
                    "Thank you for getting back to us.\n\n"
                    "We love the work you're doing at " + site_name + " and "
                    "would love to place content regularly. "
                    "For an ongoing arrangement with consistent monthly placements, "
                    "would you consider $" + str(target_price) + " per post?\n\n"
                    "We can guarantee quality content that fits your guidelines perfectly."
                )
                emails_to_send.append({
                    "to":      sender,
                    "subject": "RE: Guest Post — " + site_name,
                    "body":    neg_body,
                    "type":    "site_negotiate",
                    "meta":    {
                        "site":          site_name,
                        "quoted":        price_found,
                        "target":        target_price,
                        "sender":        sender,
                    }
                })
                site_negotiation[sender] = {"step": 1, "quoted_price": price_found, "site_name": site_name}

            elif step == 1:
                # They responded to our negotiation — accept their best
                update_pricing(niche, sender, price_found)
                confirm_body = (
                    "Perfect, that works for us!\n\n"
                    "We are excited to move forward with " + site_name + ". "
                    "Could you share your content guidelines and turnaround time? "
                    "We will get our first submission ready promptly."
                )
                emails_to_send.append({
                    "to":      sender,
                    "subject": "RE: Guest Post — Confirmed",
                    "body":    confirm_body,
                    "type":    "site_confirm",
                    "meta":    {"site": site_name, "agreed_price": price_found}
                })
                site_negotiation.pop(sender, None)
        else:
            # Site replied but no price — ask for it
            ask_body = (
                "Thanks for getting back to us!\n\n"
                "Could you share your rate card and content guidelines? "
                "We are ready to move forward and want to make sure "
                "we meet your requirements perfectly."
            )
            emails_to_send.append({
                "to":      sender,
                "subject": "RE: Guest Post — Quick Follow Up",
                "body":    ask_body,
                "type":    "site_ask_rate",
                "meta":    {"site": site_name}
            })

    if not emails_to_send:
        await msg.edit_text("Processed replies but nothing new to send.")
        return

    context.user_data["pending_site_replies"] = emails_to_send

    # Build preview
    first  = emails_to_send[0]
    meta   = first.get("meta", {})
    rtype  = first.get("type", "")

    if rtype == "site_negotiate":
        preview_note = (
            "Site quoted $" + str(meta.get("quoted")) + " — "
            "negotiating down to $" + str(meta.get("target"))
        )
    elif rtype == "site_confirm":
        preview_note = "Agreed rate $" + str(meta.get("agreed_price")) + " — sending confirmation"
    else:
        preview_note = "Asking for their rate"

    preview = (
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "To: " + first.get("to", "") + "\n"
        "Subject: " + first.get("subject", "") + "\n"
        + first.get("body", "")[:200] + "...\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )

    await msg.edit_text(
        "Got " + str(len(replies)) + " site replies for " + niche + ".\n\n"
        + str(len(emails_to_send)) + " emails ready.\n\n"
        + preview_note + "\n\n"
        + preview + "\n\n"
        "Reply:\n"
        "yes — send all " + str(len(emails_to_send)) + " replies\n"
        "rewrite — rewrite this one"
    )
    context.user_data["pending_action"] = "send_site_replies"


async def check_client_replies_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("niche")
    if not niche:
        await update.message.reply_text("Which niche?")
        return

    msg = await update.message.reply_text(
        "Scanning Gmail for " + niche + " client replies..."
    )

    try:
        replies = get_client_replies(days_back=14)
        niche_replies = [r for r in replies if niche.lower() in r.get("body", "").lower()
                        or r.get("interested")]
    except Exception as e:
        await msg.edit_text("Error: " + str(e)[:100])
        return

    if not niche_replies:
        await msg.edit_text(
            "No client replies for " + niche + " yet.\n"
            "Keep waiting or send more offers."
        )
        return

    # Get sites with confirmed rates for this niche
    try:
        prospects = get_prospects(niche)
        sites_with_rates = [
            {
                "name":         p.get("Site Name", ""),
                "url":          p.get("URL", ""),
                "dr":           p.get("DR", ""),
                "traffic":      p.get("Traffic", 0),
                "client_price": p.get("Client Price", ""),
                "tier":         p.get("Tier", "standard"),
            }
            for p in prospects if p.get("Client Price") or p.get("Price")
        ]
    except Exception:
        sites_with_rates = []

    emails_to_send = []
    for reply in niche_replies[:5]:
        sender      = reply.get("from", "")
        client_name = sender.split("<")[0].strip()

        try:
            email_draft = draft_client_price_email(
                client_name=client_name,
                client_email=sender,
                niche=niche,
                sites_with_prices=sites_with_rates,
            )
            emails_to_send.append({
                "to":      sender,
                "subject": email_draft["subject"],
                "body":    email_draft["body"],
                "name":    client_name,
            })
            # Register for auto negotiation
            if sites_with_rates:
                avg_price = sum(
                    float(s.get("client_price") or 170)
                    for s in sites_with_rates
                ) / max(len(sites_with_rates), 1)
                client_negotiation[sender] = {
                    "step":           0,
                    "original_price": avg_price,
                    "current_price":  avg_price,
                    "client_name":    client_name,
                    "site_name":      niche + " guest post",
                }
        except Exception:
            pass

    if not emails_to_send:
        await msg.edit_text("Could not draft replies. Check Anthropic API key.")
        return

    context.user_data["pending_client_replies"] = emails_to_send
    context.user_data["pending_action"]         = "send_client_replies"

    first   = emails_to_send[0]
    preview = (
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "To: " + first.get("to", "") + "\n"
        "Subject: " + first.get("subject", "") + "\n"
        + first.get("body", "")[:300] + "...\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )

    await msg.edit_text(
        "Got " + str(len(niche_replies)) + " client replies for " + niche + ".\n\n"
        + str(len(emails_to_send)) + " site list emails ready.\n\n"
        + preview + "\n\n"
        "Reply:\n"
        "yes — send all\n"
        "rewrite — rewrite this one"
    )


async def run_negotiation_check(bot, chat_id: int):
    """
    Runs every 30 min — checks Gmail for negotiation replies
    from clients and handles automatically.
    """
    try:
        replies = get_client_replies(days_back=2)
    except Exception:
        return

    for reply in replies:
        sender = reply.get("from", "")
        body   = reply.get("body", "").lower()

        state = client_negotiation.get(sender)
        if not state:
            continue

        step           = state.get("step", 0)
        original_price = state.get("original_price", 170)
        client_name    = state.get("client_name", "there")
        site_name      = state.get("site_name", "the placement")

        # Check if they accepted
        if any(w in body for w in ["deal", "ok", "yes", "agreed", "sounds good",
                                    "let's go", "proceed", "confirm"]):
            current = state.get("current_price", original_price)
            await bot.send_message(
                chat_id=chat_id,
                text=(
                    "Deal closed!\n\n"
                    "Client: " + client_name + "\n"
                    "Placement: " + site_name + "\n"
                    "Agreed price: $" + str(current) + "\n"
                    "Profit approx: $" + str(round(current * 0.35, 2))
                )
            )
            client_negotiation.pop(sender, None)
            continue

        # Check if they are negotiating
        if any(w in body for w in ["lower", "discount", "cheaper", "reduce",
                                    "too much", "too high", "negotiate", "better price"]):
            next_step = step + 1
            if next_step > 2:
                # Final decline
                neg = draft_negotiation_reply(client_name, original_price, 3, site_name)
                send_email(to=sender, subject=neg["subject"], body=neg["body"])
                await bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "Client " + client_name + " rejected final offer.\n"
                        "Polite decline sent."
                    )
                )
                client_negotiation.pop(sender, None)
            else:
                neg       = draft_negotiation_reply(client_name, original_price, next_step, site_name)
                new_price = calculate_discount_price(original_price, next_step)
                send_email(to=sender, subject=neg["subject"], body=neg["body"])
                client_negotiation[sender] = {
                    **state,
                    "step":          next_step,
                    "current_price": new_price,
                }
                discount = "5%" if next_step == 1 else "10% (final)"
                await bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "Negotiation — " + client_name + "\n"
                        "Asked for lower price.\n"
                        "We offered " + discount + " → $" + str(new_price) + "\n"
                        "Waiting for response..."
                    )
                )
