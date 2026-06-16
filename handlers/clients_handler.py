"""
handlers/clients_handler.py
Find clients for a specific niche via Google web search.
Finds email contacts AND Instagram/Twitter via Google.
"""
from telegram import Update
from telegram.ext import ContextTypes
from services.claude_service import find_clients, draft_client_offer
from services.sheets_service import get_prospects
from services.email_service import send_email


async def clients_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("niche")
    if not niche:
        await update.message.reply_text("Which niche? Type like: find clients fitness")
        return

    msg = await update.message.reply_text(
        "Searching for " + niche + " clients via Google..."
    )

    try:
        clients = find_clients(niche)
    except Exception as e:
        await msg.edit_text("Client search failed: " + str(e)[:100])
        return

    if not clients:
        await msg.edit_text("No clients found for " + niche + ". Try again.")
        return

    context.user_data["clients"] = clients

    # Split email vs social
    email_clients  = [c for c in clients if c.get("contact_email") and "@" in c.get("contact_email", "")]
    social_clients = [c for c in clients if not (c.get("contact_email") and "@" in c.get("contact_email", ""))]

    # Get sample sites for email
    try:
        site_samples = get_prospects(niche, limit=4)
    except Exception:
        site_samples = []

    # Draft offer emails
    offers = []
    for c in email_clients[:5]:
        try:
            offer = draft_client_offer(
                client_name=c.get("name", "there"),
                niche=niche,
                site_samples=site_samples,
            )
            offers.append({
                "to":      c.get("contact_email", ""),
                "name":    c.get("name", ""),
                "subject": offer["subject"],
                "body":    offer["body"],
            })
        except Exception:
            pass

    context.user_data["pending_offers"] = offers
    context.user_data["pending_action"] = "send_offers"

    # Build social DM section
    social_lines = []
    for c in social_clients[:4]:
        website  = c.get("website", "")
        name     = c.get("name", "")
        instagram = c.get("instagram", "")
        twitter   = c.get("twitter", "")
        handle    = instagram or twitter or name
        platform  = "Instagram" if instagram else "Twitter"
        dm_text   = (
            "Hey " + name + ", we place content on high-authority " +
            niche + " sites (DR 25-70). Could help your brand rank "
            "higher on Google. Interested in seeing what we have?"
        )
        social_lines.append(
            platform + ": " + handle + "\n"
            "DM: \"" + dm_text + "\""
        )

    # Show preview
    preview = ""
    if offers:
        o = offers[0]
        preview = (
            "Preview (email 1 of " + str(len(offers)) + "):\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "To: " + o.get("to", "") + "\n"
            "Subject: " + o.get("subject", "") + "\n"
            + o.get("body", "")[:200] + "...\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        )

    social_text = ""
    if social_lines:
        social_text = (
            "\n\nSocial clients — send manually:\n" +
            "\n\n".join(social_lines)
        )

    await msg.delete()
    await update.message.reply_text(
        "Found " + str(len(clients)) + " potential " + niche + " clients.\n"
        "Email: " + str(len(email_clients)) + " | Social: " + str(len(social_clients)) + "\n\n"
        + preview
        + social_text + "\n\n"
        "Reply:\n"
        "yes — send " + str(len(offers)) + " emails\n"
        "rewrite — rewrite preview email"
    )


async def handle_instagram_client(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle: "instagram client fitfuel replied email is marcus@fitfuel.com"
    Bot sends site list email to that address.
    """
    text  = update.message.text.strip().lower()
    niche = context.user_data.get("niche", "")

    # Extract email from message
    import re
    email_match = re.search(r'[\w.+-]+@[\w-]+\.[a-z]{2,}', text)
    if not email_match:
        await update.message.reply_text(
            "Please include the email like:\n"
            "instagram client fitfuel replied email is marcus@fitfuel.com"
        )
        return

    client_email = email_match.group(0)
    client_name  = ""
    for word in ["instagram client", "twitter client", "client"]:
        if word in text:
            after = text.split(word)[1].strip()
            client_name = after.split("replied")[0].strip().title()
            break

    msg = await update.message.reply_text(
        "Preparing site list for " + client_name + "..."
    )

    try:
        from services.sheets_service import get_prospects
        from services.claude_service import draft_client_price_email
        sites = get_prospects(niche)
        sites_with_prices = [
            {
                "name":         s.get("Site Name", ""),
                "url":          s.get("URL", ""),
                "dr":           s.get("DR", ""),
                "traffic":      s.get("Traffic", 0),
                "client_price": s.get("Client Price", ""),
                "tier":         s.get("Tier", "standard"),
            }
            for s in sites if s.get("Client Price")
        ]

        email_draft = draft_client_price_email(
            client_name=client_name,
            client_email=client_email,
            niche=niche,
            sites_with_prices=sites_with_prices,
        )

        context.user_data["social_client_email"] = {
            "to":      client_email,
            "subject": email_draft["subject"],
            "body":    email_draft["body"],
            "name":    client_name,
        }
        context.user_data["pending_action"] = "send_social_client"

        preview = (
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "To: " + client_email + "\n"
            "Subject: " + email_draft["subject"] + "\n"
            + email_draft["body"][:300] + "...\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        )

        await msg.edit_text(
            "Site list ready for " + client_name + ":\n\n"
            + preview + "\n\n"
            "Reply:\n"
            "yes — send this email\n"
            "rewrite — change it"
        )
    except Exception as e:
        await msg.edit_text("Failed: " + str(e)[:100])
