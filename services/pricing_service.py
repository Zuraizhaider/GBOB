"""
services/pricing_service.py
All pricing logic — markup, discounts, negotiation steps.
"""

def calculate_client_price(site_price: float) -> float:
    """
    Sites $200 or under → 70% markup
    Sites above $200    → 55% markup
    """
    if site_price <= 200:
        return round(site_price * 1.70, 2)
    else:
        return round(site_price * 1.55, 2)


def calculate_discount_price(client_price: float, step: int) -> float:
    """
    step 1 → 5% off client price
    step 2 → 10% off client price (final offer)
    """
    if step == 1:
        return round(client_price * 0.95, 2)
    elif step == 2:
        return round(client_price * 0.90, 2)
    return client_price


def get_negotiation_reply(
    client_name: str,
    site_name: str,
    original_price: float,
    step: int,
) -> dict:
    """
    Returns {subject, body, new_price, is_final}
    step 1 = first discount offer (5% off)
    step 2 = final discount offer (10% off)
    step 3 = polite decline (client rejected final)
    """
    new_price = calculate_discount_price(original_price, step)

    if step == 1:
        return {
            "new_price": new_price,
            "is_final": False,
            "body": (
                f"Hi,\n\nThank you for your interest in a guest post placement on {site_name}.\n\n"
                f"We understand budget is important, so we are happy to offer you a 5% discount "
                f"— bringing your price down to ${new_price:.2f}.\n\n"
                f"This reflects the high authority and traffic of the site, which delivers "
                f"real SEO value for your brand.\n\n"
                f"Would you like to proceed at ${new_price:.2f}?\n\nBest regards"
            ),
            "subject": f"Re: Guest Post Placement — Special Offer for {client_name}",
        }
    elif step == 2:
        return {
            "new_price": new_price,
            "is_final": True,
            "body": (
                f"Hi,\n\nI appreciate your patience. As our absolute final offer, "
                f"we can go to a 10% discount — ${new_price:.2f}.\n\n"
                f"This is the lowest we can go while maintaining the quality of placement "
                f"you deserve. We cannot go further than this.\n\n"
                f"Shall we proceed at ${new_price:.2f}? We would love to have you on board.\n\nBest regards"
            ),
            "subject": f"Re: Guest Post Placement — Final Offer for {client_name}",
        }
    else:
        return {
            "new_price": original_price,
            "is_final": True,
            "body": (
                f"Hi,\n\nThank you for considering us. We completely understand if the "
                f"pricing does not work for you right now.\n\n"
                f"Our placements are priced to reflect genuine DR and traffic value. "
                f"If your budget changes or you would like to explore other options, "
                f"please do not hesitate to reach out — we would love to work with you.\n\nBest regards"
            ),
            "subject": f"Re: Guest Post Placement — Thank You",
        }
