"""
services/seo_service.py
FREE version — no paid APIs.
Scrapes Ahrefs free checker for DR, Similarweb for traffic.
Uses Playwright headless browser to avoid bot detection.
"""
import asyncio
import re
from playwright.async_api import async_playwright, TimeoutError as PWTimeout
from config import DR_MIN, SPAM_MAX, TRAFFIC_MIN, TRAFFIC_PREMIUM


# ── helpers ──────────────────────────────────────────────────────────────────

def _extract_domain(url: str) -> str:
    from urllib.parse import urlparse
    parsed = urlparse(url if url.startswith("http") else f"https://{url}")
    return parsed.netloc.replace("www.", "")


def _parse_traffic_str(text: str) -> int:
    """Convert '1.2M', '450K', '12,345' → int."""
    text = text.strip().replace(",", "").upper()
    if "M" in text:
        return int(float(text.replace("M", "")) * 1_000_000)
    if "K" in text:
        return int(float(text.replace("K", "")) * 1_000)
    try:
        return int(re.sub(r"[^\d]", "", text))
    except ValueError:
        return 0


# ── Ahrefs free DR checker ────────────────────────────────────────────────────

async def _get_dr_ahrefs(domain: str, page) -> int:
    """
    Scrape https://ahrefs.com/website-authority-checker/?input=domain
    Returns DR as int, or 0 on failure.
    """
    try:
        url = f"https://ahrefs.com/website-authority-checker/?input={domain}"
        await page.goto(url, wait_until="networkidle", timeout=30_000)

        # Wait for the DR number to appear — it's inside a element with
        # data-value or a large bold number near "Domain Rating"
        await page.wait_for_selector("text=Domain Rating", timeout=15_000)

        # Extract the DR value — Ahrefs renders it as a big number next to label
        # Try multiple selectors as Ahrefs may change their markup
        selectors = [
            "[data-value]",
            ".js-dr",
            "//span[contains(@class,'value')]",
        ]
        for sel in selectors:
            try:
                el = page.locator(sel).first
                val = await el.text_content(timeout=5_000)
                if val and val.strip().isdigit():
                    return int(val.strip())
            except Exception:
                pass

        # Fallback: find any number 0-100 near "Domain Rating" text
        content = await page.content()
        match = re.search(
            r"Domain Rating[^<]*<[^>]*>(\d{1,3})<",
            content, re.IGNORECASE
        )
        if match:
            return int(match.group(1))

    except Exception:
        pass
    return 0


# ── Similarweb public traffic data ───────────────────────────────────────────

async def _get_traffic_similarweb(domain: str, page) -> int:
    """
    Scrape https://www.similarweb.com/website/{domain}/
    Returns estimated monthly visits as int, or 0 on failure.
    """
    try:
        url = f"https://www.similarweb.com/website/{domain}/"
        await page.goto(url, wait_until="networkidle", timeout=30_000)

        # Look for "Total Visits" section
        await page.wait_for_selector("text=Total Visits", timeout=15_000)

        content = await page.content()

        # Similarweb shows traffic like "1.2M" or "450.3K" near "Total Visits"
        match = re.search(
            r"Total Visits[^<]{0,200}?([\d,.]+[MKmk]?)\s*(?:visits)?",
            content, re.IGNORECASE | re.DOTALL
        )
        if match:
            return _parse_traffic_str(match.group(1))

        # Fallback: look for any M/K number in the hero stats
        matches = re.findall(r'"totalVisits"\s*:\s*"?([\d,.]+[MKmk]?)"?', content)
        if matches:
            return _parse_traffic_str(matches[0])

    except Exception:
        pass
    return 0


# ── Spam score heuristic (no free API exists) ─────────────────────────────────

async def _estimate_spam_score(domain: str, page) -> float:
    """
    Rough spam heuristic based on:
    - Very low DR (<5) with claimed high traffic → suspicious
    - Domain age via whois text on a free whois site
    - Returns 0–100 float (lower is safer)
    We keep this lightweight — just flag obvious cases.
    """
    score = 0.0
    try:
        url = f"https://www.whois.com/whois/{domain}"
        await page.goto(url, wait_until="domcontentloaded", timeout=20_000)
        content = await page.content()

        # Very new domains (created this year) = higher spam risk
        current_year = 2026
        years = re.findall(r"Creation Date.*?(\d{4})", content, re.IGNORECASE)
        if years:
            creation_year = int(years[0])
            age_years = current_year - creation_year
            if age_years < 1:
                score += 40
            elif age_years < 2:
                score += 20
            elif age_years < 3:
                score += 10

        # Bulk/privacy registrar names associated with spam
        shady_registrars = ["namecheap", "godaddy whois privacy", "domains by proxy"]
        content_lower = content.lower()
        if any(r in content_lower for r in shady_registrars):
            score += 5   # minor signal only

    except Exception:
        pass
    return min(score, 100.0)


# ── Main entry point ──────────────────────────────────────────────────────────

async def get_metrics(url: str) -> dict:
    """
    Returns {dr, traffic, spam_score, tier, passed, url, domain}
    Uses a single Playwright browser instance across all three scrapers.
    """
    domain = _extract_domain(url)
    metrics = {
        "url": url,
        "domain": domain,
        "dr": 0,
        "pa": 0,
        "traffic": 0,
        "spam_score": 0.0,
        "tier": None,
        "passed": False,
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ]
        )
        # Use a realistic user agent to reduce bot detection
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        # Run all three scrapers sequentially on the same page/context
        metrics["dr"]          = await _get_dr_ahrefs(domain, page)
        metrics["traffic"]     = await _get_traffic_similarweb(domain, page)
        metrics["spam_score"]  = await _estimate_spam_score(domain, page)

        await browser.close()

    # Evaluate thresholds
    metrics["passed"] = (
        metrics["dr"]          >= DR_MIN
        and metrics["spam_score"] <= SPAM_MAX
        and metrics["traffic"]    >= TRAFFIC_MIN
    )

    if metrics["traffic"] >= TRAFFIC_PREMIUM:
        metrics["tier"] = "premium"
    elif metrics["traffic"] >= TRAFFIC_MIN:
        metrics["tier"] = "standard"

    return metrics
