"""
handlers/chat_handler.py
Free chat with Claude — ask anything about guest posting,
SEO, outreach strategy, pricing, or your current niche status.
"""
from telegram import Update
from telegram.ext import ContextTypes
from config import ANTHROPIC_API_KEY
import anthropic

SYSTEM_PROMPT = """You are a friendly and expert guest post outreach assistant and SEO consultant.
You help users build a guest post link-building business.

You know everything about:
- Finding guest post sites (DR, traffic, spam scores)
- Writing outreach pitch emails
- Pricing guest posts (typical range $50-$500)
- Finding clients who need backlinks
- Closing deals with 50% margin
- SEO strategy and link building

Keep replies concise and practical. Use bullet points for lists.
If asked about commands, remind them of the available bot commands.

Available bot commands:
- [niche] [number] e.g. "fitness 10" — find prospects
- email rates — scrape site pricing
- draft pitches — write pitch emails
- send top [N] — send pitches with approval
- find clients for [niche] — find brands needing links
- send offers to client batch [N] — send client offers
- send pdf [niche] to [email] — send client PDF
- check replies [niche] — scan Gmail for site replies
- check client replies — scan Gmail for client responses
- follow up [niche] — send follow-up emails
- show prospects [niche] — list all sites
- niche status [niche] — full dashboard
"""


async def chat_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle any free-text message as a chat with Claude."""
    user_message = update.message.text.strip()

    # Build conversation history from context
    history = context.user_data.get("chat_history", [])
    history.append({"role": "user", "content": user_message})

    # Keep last 10 messages for context
    if len(history) > 10:
        history = history[-10:]

    # Show typing indicator
    await update.message.chat.send_action("typing")

    try:
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",  # fast + cheap for chat
            max_tokens=600,
            system=SYSTEM_PROMPT,
            messages=history,
        )
        reply = response.content[0].text.strip()

        # Save assistant reply to history
        history.append({"role": "assistant", "content": reply})
        context.user_data["chat_history"] = history

        await update.message.reply_text(reply, parse_mode="Markdown")

    except Exception as e:
        if "placeholder" in ANTHROPIC_API_KEY or len(ANTHROPIC_API_KEY) < 20:
            await update.message.reply_text(
                "🔑 Free chat needs your Anthropic API key.\n\n"
                "Add it in Railway Variables → `ANTHROPIC_API_KEY` → paste real key.\n\n"
                "In the meantime, use the commands like `fitness 10` — those work fine!",
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(
                f"⚠️ Chat error: {str(e)[:100]}\n\nTry again in a moment."
            )
