"""
handlers/prospect_handler.py
Full auto flow - one command does everything.
Creates/updates Sheet automatically.
"""
import asyncio
from telegram import Update
from telegram.ext import ContextTypes
from services.claude_service import generate_keywords, draft_pitch
from services.search_service import search_google, scrape_contact_info
from services.seo_service import get_metrics
from services.sheets_service import append_prospects, get_prospects, update_pitch


async def prospect_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    niche = context.user_data.get("niche", "fitness")
    count = context.user_data.get("keyword_count", 10)
    context.user_data["awaiting_niche"] = False

    msg = await update.message.reply_text(
        "Searching for " + niche + " prospects..."
    )

    # Step 1 - Generate keywords
    await msg.edit_text("Generating " + str(count) + " keywords for " + niche + "...")
    try:
        keywords = generate_keywords(niche, count)
    except Exception as e:
        await msg.edit_text("Keyword generation failed: " + str(e)[:100])
        return

    # Step 2 - Search Google
    await msg.edit_text("Searching Google...")
    all_urls = set()
    for kw in keywords:
        try:
            urls = await search_google(kw, num=10)
            all_urls.update(urls)
        except Exception:
            pass

    await msg.edit_text("Found " + str(len(all_urls)) + " URLs. Qualifying...")

    # Step 3 - Qualify sites
    qualified = []
    semaphore = asyncio.Semaphore(5)

    async def qualify(url):
        async with semaphore:
            try:
                metrics = await get_metrics(url)
                if metrics["passed"]:
                    contact = await scrape_contact_info(url)
                    return {**metrics, **contact, "url": url}
            except Exception:
                pass
        return None

    results = await asyncio.gather(*[qualify(u) for u in all_urls])
    qualified = [r for r in results if r]

    if not qualified:
        await msg.edit_text(
            "No sites passed qualification for " + niche + ". "
            "Try more keywords or a broader niche."
        )
        return

    # Step 4 - Save to Sheet (creates tab automatically if not exists)
    await msg.edit_text("Saving to Sheet...")
    try:
        append_prospects(niche, qualified)
    except Exception as e:
        await msg.edit_text("Sheets error: " + str(e)[:100])
        return

    standard = [q for q in qualified if q.get("tier") == "standard"]
    premium  = [q for q in qualified if q.get("tier") == "premium"]
    context.user_data["prospects"] = qualified
    context.user_data["niche"]     = niche

    # Step 5 - Auto draft pitch emails
    await msg.edit_text("Drafting pitch emails...")
    prospects = get_prospects(niche)
    pitches   = []

    for site in prospects[:20]:
        url     = site.get("URL", site.get("url", ""))
        name    = site.get("Site Name", site.get("site_name", url))
        traffic = int(site.get("Traffic", site.get("traffic", 0)) or 0)
        email   = site.get("Email", site.get("email", ""))
        twitter = site.get("Twitter", site.get("twitter", ""))
        instagram = site.get("Instagram", site.get("instagram", ""))

        if not email and not twitter and not instagram:
            continue

        try:
            pitch = draft_pitch(
                site_name=name,
                site_url=url,
                niche=niche,
                site_price=None,
                traffic=traffic,
            )
            pitches.append({
                "to":        email,
                "url":       url,
                "name":      name,
                "subject":   pitch["subject"],
                "body":      pitch["body"],
                "twitter":   twitter,
                "instagram": instagram,
            })
            update_pitch(niche, url, pitch["subject"], pitch["body"])
        except Exception:
            pass

    context.user_data["pending_pitches"] = pitches
    context.user_data["pending_action"]  = "send_pitches"

    # Split email vs social
    email_pitches  = [p for p in pitches if p.get("to")]
    social_pitches = [p for p in pitches if not p.get("to") and
                     (p.get("twitter") or p.get("instagram"))]

    # Build social DM text
    social_lines = []
    for p in social_pitches[:3]:
        handle = p.get("twitter") or p.get("instagram", "")
        platform = "Twitter" if p.get("twitter") else "Instagram"
        social_lines.append(
            platform + ": " + handle + "\n"
            "DM: \"Hey, we place quality guest content on niche sites. "
            "Do you accept contributors? Happy to share more details!\""
        )

    # Show first pitch preview
    preview = ""
    if email_pitches:
        p = email_pitches[0]
        preview = (
            "Preview:\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "To: " + p.get("to", "") + "\n"
            "Subject: " + p.get("subject", "") + "\n"
            + p.get("body", "")[:200] + "...\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        )

    social_text = ""
    if social_lines:
        social_text = (
            "\n\nSocial DMs (send manually):\n" +
            "\n\n".join(social_lines)
        )

    await msg.delete()

    # Message 1 - short summary
    await update.message.reply_text(
        "Found " + str(len(qualified)) + " prospects for " + niche + ".\n"
        + str(len(premium)) + " Premium | " + str(len(standard)) + " Standard.\n"
        "Sheet updated ✅"
    )

    # Message 2 - email preview
    await update.message.reply_text(
        str(len(email_pitches)) + " pitch emails drafted.\n\n"
        + preview
        + social_text + "\n\n"
        "Reply:\n"
        "yes — send all " + str(len(email_pitches)) + " emails\n"
        "rewrite — rewrite preview email fresh"
    )
