"""
handlers/pdf_handler.py
"send rates pdf of [niche]"
→ reads interested clients from Gmail for that niche
→ generates PDF with niche sites + YOUR prices (70% or 55% markup)
→ emails PDF only to interested clients for that niche
→ registers each client for negotiation tracking
"""
import os
from telegram import Update
from telegram.ext import ContextTypes
from services.pdf_service import generate_pdf
from services.sheets_service import get_prospects
from services.email_service import send_email
from services.gmail_service import get_client_replies
from services.pricing_service import calculate_client_price
from services.claude_service import generate_pdf_copy
from handlers.negotiation_handler import register_negotiation


async def pdf_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("pdf_niche") or context.user_data.get("niche", "")

    if not niche:
        await update.message.reply_text(
            "⚠️ Which niche? Type `send rates pdf of fitness` or `send rates pdf of travel`",
            parse_mode="Markdown"
        )
        return

    msg = await update.message.reply_text(
        f"📄 Preparing *{niche}* rates PDF…\nScanning Gmail for interested clients…",
        parse_mode="Markdown"
    )

    # 1. Load prospects for this niche from Sheet
    try:
        sites = get_prospects(niche)
    except Exception as e:
        await msg.edit_text(f"❌ Sheets error: {e}")
        return

    if not sites:
        await msg.edit_text(
            f"⚠️ No prospects found for *{niche}*. Run `{niche} 10` first.",
            parse_mode="Markdown"
        )
        return

    # 2. Apply correct pricing to each site
    for site in sites:
        raw_price = float(site.get("Price") or 100)
        site["client_price"] = calculate_client_price(raw_price)
        site["Client Price"] = site["client_price"]

    # 3. Find interested clients from Gmail for this niche
    all_replies = get_client_replies(days_back=30)
    interested_clients = [
        r for r in all_replies
        if r["interested"] and niche.lower() in r["body"].lower()
    ]

    if not interested_clients:
        await msg.edit_text(
            f"📭 No interested *{niche}* clients found in Gmail yet.\n\n"
            f"Wait for client replies then run `send rates pdf of {niche}` again.",
            parse_mode="Markdown"
        )
        return

    await msg.edit_text(
        f"📄 Generating PDF for {len(sites)} {niche} sites…\n"
        f"Sending to {len(interested_clients)} interested clients…",
        parse_mode="Markdown"
    )

    # 4. Generate PDF
    try:
        pdf_path = generate_pdf(niche, sites)
    except Exception as e:
        await msg.edit_text(f"❌ PDF generation failed: {e}")
        return

    # 5. Generate email body
    try:
        email_body = generate_pdf_copy(niche, sites)
        import re
        plain_body = re.sub(r"\*\*?|__?|#{1,6}\s|`", "", email_body)
    except Exception:
        plain_body = (
            f"Hi,\n\nPlease find attached our curated {niche} guest post site list "
            f"with pricing.\n\n"
            f"Let us know which sites interest you and we will get started right away.\n\n"
            f"Best regards"
        )

    # 6. Send to each interested client + register for negotiation
    sent = 0
    failed = 0

    for client in interested_clients:
        client_email = client["from"]
        client_name  = client["from"].split("<")[0].strip()

        ok = send_email(
            to=client_email,
            subject=f"{niche.title()} Guest Post Sites — Rates & Placements",
            body=plain_body,
            attachment_path=pdf_path,
        )

        if ok:
            sent += 1
            # Register for auto negotiation
            avg_price = sum(
                float(s.get("client_price", 170)) for s in sites
            ) / max(len(sites), 1)
            register_negotiation(
                client_email=client_email,
                client_name=client_name,
                site_name=f"{niche} guest post sites",
                original_price=avg_price,
            )
        else:
            failed += 1

    # Clean up temp PDF
    try:
        os.remove(pdf_path)
    except Exception:
        pass

    await msg.edit_text(
        f"🎉 *{niche.title()} rates PDF sent!*\n\n"
        f"• Sites in PDF: {len(sites)}\n"
        f"• Clients emailed: {sent}\n"
        f"• Failed: {failed}\n\n"
        f"I am now watching for negotiation replies automatically.\n"
        f"You will be notified when a deal closes or fails! 🤝",
        parse_mode="Markdown"
    )
