"""
services/claude_service.py
All Claude API calls with world-class sales copywriting persona.
"""
import anthropic
import json
from config import ANTHROPIC_API_KEY

_client = None

def _get_client():
    global _client
    if not ANTHROPIC_API_KEY:
        raise Exception(
            "Script writing needs your Anthropic API key.\n"
            "Add ANTHROPIC_API_KEY in Railway Variables."
        )
    if _client is None:
        _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


def _ask(system: str, user: str, max_tokens: int = 1500) -> str:
    response = _get_client().messages.create(
        model="claude-opus-4-5",
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return response.content[0].text.strip()


OUTREACH_PERSONA = """You are the world's best B2B sales copywriter and outreach specialist.
You have 20 years of experience writing cold emails that get replies.
Your emails are:
- Personal and specific to the recipient — never generic or templated
- Professional but warm — like a real human reaching out, not a corporation
- Concise — under 180 words, every word earns its place
- Compelling — clear value proposition in the first two sentences
- Natural — reads like it was written just for this one person
- Never pushy or salesy — curious and collaborative tone
You always write subject lines that get opened.
Return ONLY valid JSON with keys 'subject' and 'body'. No markdown."""


def generate_keywords(niche: str, count: int = 10) -> list[str]:
    system = (
        "You are an SEO expert specialising in guest post outreach. "
        "Return ONLY a JSON array of strings — no explanation, no markdown."
    )
    user = (
        f"Generate the {count} best Google search queries to find "
        f"guest posting opportunities in the '{niche}' niche. "
        "Include variations like 'write for us', 'contribute', 'guest post', "
        "'submit article', and niche-specific terms. "
        "Return ONLY a JSON array."
    )
    raw = _ask(system, user)
    raw = raw.strip().lstrip("```json").rstrip("```").strip()
    return json.loads(raw)


def draft_pitch(
    site_name: str,
    site_url: str,
    niche: str,
    site_price: float = None,
    traffic: int = 0,
    extra_instruction: str = "",
) -> dict:
    """Write a professional pitch email to a site owner asking for rates."""
    user = (
        f"Write a guest post outreach email to the team at {site_name} ({site_url}).\n"
        f"Their niche: {niche}. Monthly traffic: ~{traffic:,}.\n"
        f"{extra_instruction}\n\n"
        "Goals of this email:\n"
        "1. Compliment something specific about their site/content\n"
        "2. Introduce yourself as a content professional\n"
        "3. Ask about their guest post guidelines and rates\n"
        "4. Make it feel personal — not like a mass outreach\n\n"
        "Under 160 words. Subject line must be specific to this site.\n"
        "Return ONLY JSON: {\"subject\": \"...\", \"body\": \"...\"}"
    )
    raw = _ask(OUTREACH_PERSONA, user, max_tokens=600)
    raw = raw.strip().lstrip("```json").rstrip("```").strip()
    return json.loads(raw)


def draft_reply_to_site(
    site_name: str,
    site_rate: float,
    niche: str,
    client_price: float,
) -> dict:
    """Write reply to site confirming we want to work with them."""
    user = (
        f"Write a reply email to {site_name} who has quoted ${site_rate} per guest post.\n"
        f"Niche: {niche}.\n\n"
        "We want to:\n"
        "1. Thank them for their response\n"
        "2. Confirm we are interested in moving forward\n"
        "3. Ask about their content requirements and turnaround time\n"
        "4. Sound like an experienced professional content team\n\n"
        "Under 120 words. Warm and professional.\n"
        "Return ONLY JSON: {\"subject\": \"...\", \"body\": \"...\"}"
    )
    raw = _ask(OUTREACH_PERSONA, user, max_tokens=400)
    raw = raw.strip().lstrip("```json").rstrip("```").strip()
    return json.loads(raw)


def draft_client_offer(
    client_name: str,
    niche: str,
    site_samples: list[dict],
    extra_instruction: str = "",
) -> dict:
    """Write a cold offer email to a potential client."""
    samples_text = "\n".join(
        f"- {s.get('Site Name', s.get('name', ''))} "
        f"(DR {s.get('DR', s.get('dr', '?'))}, "
        f"{int(s.get('Traffic', s.get('traffic', 0)) or 0):,}/mo traffic)"
        for s in site_samples[:4]
    )
    user = (
        f"Write a cold outreach email to {client_name}, a brand in the '{niche}' niche.\n"
        f"We offer guest post placements on high-authority {niche} sites.\n"
        f"Sample sites we work with:\n{samples_text}\n"
        f"{extra_instruction}\n\n"
        "Goals:\n"
        "1. Open with their specific SEO challenge (ranking in competitive niche)\n"
        "2. Position our service as the solution — real sites, real traffic, real DR\n"
        "3. Make the value crystal clear in 2 sentences\n"
        "4. Offer to send a full site list if they reply\n"
        "5. One clear CTA — reply to see available sites\n\n"
        "Under 180 words. High converting. Specific to their business.\n"
        "Return ONLY JSON: {\"subject\": \"...\", \"body\": \"...\"}"
    )
    raw = _ask(OUTREACH_PERSONA, user, max_tokens=600)
    raw = raw.strip().lstrip("```json").rstrip("```").strip()
    return json.loads(raw)


def draft_client_price_email(
    client_name: str,
    client_email: str,
    niche: str,
    sites_with_prices: list[dict],
) -> dict:
    """
    Write email to interested client with our prices (with markup applied).
    """
    site_list = "\n".join(
        f"- {s.get('name', '')} | DR {s.get('dr', '?')} | "
        f"{int(s.get('traffic', 0) or 0):,}/mo | ${s.get('client_price', '?')}/post"
        for s in sites_with_prices[:8]
    )
    user = (
        f"Write a follow-up email to {client_name} ({client_email}) "
        f"who expressed interest in our {niche} guest post service.\n\n"
        f"Here are the available sites with our pricing:\n{site_list}\n\n"
        "Goals:\n"
        "1. Thank them for their interest\n"
        "2. Present the site list clearly with value framing\n"
        "3. Highlight DR and traffic as proof of quality\n"
        "4. Ask them to choose which sites they want\n"
        "5. Create mild urgency — sites book up\n\n"
        "Under 200 words. Confident and professional.\n"
        "Return ONLY JSON: {\"subject\": \"...\", \"body\": \"...\"}"
    )
    raw = _ask(OUTREACH_PERSONA, user, max_tokens=700)
    raw = raw.strip().lstrip("```json").rstrip("```").strip()
    return json.loads(raw)


def draft_negotiation_reply(
    client_name: str,
    original_price: float,
    step: int,
    site_name: str,
) -> dict:
    """
    Write negotiation reply.
    step 1 = 5% off
    step 2 = 10% off (final)
    step 3 = polite decline
    """
    from services.pricing_service import calculate_discount_price
    if step == 1:
        new_price = calculate_discount_price(original_price, 1)
        user = (
            f"Write a negotiation reply to {client_name} who asked for a lower price "
            f"on a {site_name} guest post placement.\n"
            f"Original price: ${original_price}. Offer them ${new_price} (5% off).\n"
            "Position this as a special one-time discount because we value the relationship.\n"
            "Confident but friendly. Under 100 words.\n"
            "Return ONLY JSON: {\"subject\": \"...\", \"body\": \"...\"}"
        )
    elif step == 2:
        new_price = calculate_discount_price(original_price, 2)
        user = (
            f"Write a final offer reply to {client_name}.\n"
            f"Our absolute best price: ${new_price} (10% off from ${original_price}).\n"
            "Make clear this is the final price — no further discounts possible.\n"
            "Still warm and professional. Under 100 words.\n"
            "Return ONLY JSON: {\"subject\": \"...\", \"body\": \"...\"}"
        )
    else:
        user = (
            f"Write a polite decline to {client_name} who rejected our final offer.\n"
            "Thank them, leave the door open for future collaboration.\n"
            "Under 80 words. Gracious and professional.\n"
            "Return ONLY JSON: {\"subject\": \"...\", \"body\": \"...\"}"
        )
    raw = _ask(OUTREACH_PERSONA, user, max_tokens=400)
    raw = raw.strip().lstrip("```json").rstrip("```").strip()
    return json.loads(raw)


def find_clients(niche: str) -> list[dict]:
    """Find brands/businesses that need backlinks in this niche."""
    system = (
        "You are a B2B sales researcher. Find real businesses that need SEO backlinks. "
        "Return ONLY a JSON array."
    )
    user = (
        f"Find 8 real businesses or brands in the '{niche}' niche that would benefit "
        "from guest post backlinks to improve their Google rankings.\n"
        "Focus on: brands with products/services, active websites, clear SEO needs.\n"
        "For each provide: name, website, contact_email (best guess), reason (why they need links).\n"
        "Return ONLY a JSON array of objects with keys: name, website, contact_email, reason."
    )
    response = _get_client().messages.create(
        model="claude-opus-4-5",
        max_tokens=2000,
        system=system,
        messages=[{"role": "user", "content": user}],
        tools=[{"type": "web_search_20250305", "name": "web_search"}]
    )
    text = " ".join(b.text for b in response.content if hasattr(b, "text"))
    text = text.strip().lstrip("```json").rstrip("```").strip()
    try:
        return json.loads(text)
    except Exception:
        return []


def generate_pdf_copy(niche: str, sites: list[dict]) -> str:
    """Generate PDF report copy."""
    system = "You are a professional copywriter. Return clean Markdown."
    user = (
        f"Write a 3-sentence executive summary for a '{niche}' guest post site list "
        "we are sending to a client. Emphasise authority, traffic, and ROI. "
        "Then write a short closing CTA paragraph to reply and book a call."
    )
    return _ask(system, user, max_tokens=400)
