"""
handlers/negotiation_handler.py
Fully automatic negotiation via Gmail.
Bot reads client replies, responds with discounts, notifies owner on close/fail.
"""
import asyncio
from services.gmail_service import get_client_replies
from services.email_service import send_email
from services.pricing_service import get_negotiation_reply, calculate_client_price
from config import BOT_TOKEN

# Track negotiation state per client email
# {client_email: {step, original_price, site_name, client_name}}
negotiation_state: dict = {}


async def run_negotiation_check(bot, chat_id: int):
    """
    Called periodically — scans Gmail for negotiation replies
    and responds automatically. Notifies owner when deal closes or fails.
    """
    replies = get_client_replies(days_back=3)

    for reply in replies:
        sender = reply["from"]
        body   = reply["body"].lower()

        # Skip if not a negotiation reply
        if not any(w in body for w in ["discount", "lower", "cheaper", "negotiate",
                                        "too much", "too high", "reduce", "price"]):
            # Check if it is a deal acceptance
            if any(w in body for w in ["yes", "deal", "proceed", "ok", "sounds good",
                                        "let's do", "agreed", "confirm"]):
                state = negotiation_state.get(sender)
                if state:
                    await bot.send_message(
                        chat_id=chat_id,
                        text=(
                            f"🎉 *Deal Closed!*\n\n"
                            f"Client: {state.get('client_name', sender)}\n"
                            f"Site: {state.get('site_name', '')}\n"
                            f"Agreed price: *${state.get('current_price', '?')}*\n\n"
                            f"Time to deliver the guest post placement!"
                        ),
                        parse_mode="Markdown"
                    )
                    negotiation_state.pop(sender, None)
            continue

        # Get current negotiation state for this client
        state = negotiation_state.get(sender, {
            "step": 0,
            "original_price": 170,  # default, updated from sheet
            "current_price": 170,
            "client_name": reply["from"].split("<")[0].strip(),
            "site_name": "the site",
        })

        next_step = state["step"] + 1

        if next_step > 2:
            # Already gave final offer — politely decline further negotiation
            neg = get_negotiation_reply(
                client_name=state["client_name"],
                site_name=state["site_name"],
                original_price=state["original_price"],
                step=3,
            )
            send_email(
                to=sender,
                subject=neg["subject"],
                body=neg["body"],
            )
            await bot.send_message(
                chat_id=chat_id,
                text=(
                    f"❌ *Deal Failed*\n\n"
                    f"Client: {state.get('client_name', sender)}\n"
                    f"They rejected our final 10% discount offer.\n"
                    f"Polite decline email sent."
                ),
                parse_mode="Markdown"
            )
            negotiation_state.pop(sender, None)
            continue

        # Send discount offer
        neg = get_negotiation_reply(
            client_name=state["client_name"],
            site_name=state["site_name"],
            original_price=state["original_price"],
            step=next_step,
        )

        send_email(
            to=sender,
            subject=neg["subject"],
            body=neg["body"],
        )

        # Update state
        negotiation_state[sender] = {
            **state,
            "step": next_step,
            "current_price": neg["new_price"],
        }

        discount_pct = "5%" if next_step == 1 else "10% (final)"
        await bot.send_message(
            chat_id=chat_id,
            text=(
                f"🤝 *Negotiation Update*\n\n"
                f"Client: {state.get('client_name', sender)}\n"
                f"They asked for a discount.\n"
                f"We offered {discount_pct} → *${neg['new_price']}*\n"
                f"Waiting for their response…"
            ),
            parse_mode="Markdown"
        )


def register_negotiation(
    client_email: str,
    client_name: str,
    site_name: str,
    original_price: float,
):
    """Register a new client for negotiation tracking."""
    negotiation_state[client_email] = {
        "step": 0,
        "original_price": original_price,
        "current_price": original_price,
        "client_name": client_name,
        "site_name": site_name,
    }
