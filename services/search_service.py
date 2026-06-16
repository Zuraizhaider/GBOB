"""
services/search_service.py
FREE version — no SerpAPI, no Google CSE.
Uses Playwright to:
  1. Search Google (or DuckDuckGo fallback) for candidate sites
  2. Scrape contact info (email, Twitter, LinkedIn) from each site
  3. Scrape write-for-us pages for pricing
"""
import asyncio
import re
from urllib.parse import urlparse, urljoin, quote_plus
from playwright.async_api import async_playwright, TimeoutError as PWTimeout


# ── Google Search via Playwright ──────────────────────────────────────────────

async def search_google(query: str, num: int = 10) -> list[str]:
    """
    Search Google for [query] and return up to [num] organic result URLs.
    Falls back to DuckDuckGo if Google blocks the request.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage",
                  "--disable-blink-features=AutomationControlled"]
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        # Hide webdriver flag
        await page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        urls = []
        try:
            urls = await _google_search(page, query, num)
        except Exception:
            pass

        # Fallback to DuckDuckGo if Google returned nothing or blocked
        if not urls:
            try:
                urls = await _ddg_search(page, query, num)
            except Exception:
                pass

        await browser.close()
        return urls


async def _google_search(page, query: str, num: int) -> list[str]:
    encoded = quote_plus(query)
    await page.goto(
        f"https://www.google.com/search?q={encoded}&num={num}",
        wait_until="domcontentloaded",
        timeout=20_000,
    )

    # Accept cookies dialog if it appears (EU)
    try:
        btn = page.locator("button:has-text('Accept all')").first
        if await btn.is_visible(timeout=3_000):
            await btn.click()
            await page.wait_for_timeout(1_000)
    except Exception:
        pass

    # Extract organic result links — Google puts them in <a> tags inside #search
    links = await page.eval_on_selector_all(
        "#search a[href]",
        """els => els
            .map(a => a.href)
            .filter(h => h.startsWith('http') && !h.includes('google.com'))
        """
    )
    return _clean_urls(links)[:num]


async def _ddg_search(page, query: str, num: int) -> list[str]:
    encoded = quote_plus(query)
    await page.goto(
        f"https://html.duckduckgo.com/html/?q={encoded}",
        wait_until="domcontentloaded",
        timeout=20_000,
    )
    links = await page.eval_on_selector_all(
        "a.result__url",
        "els => els.map(a => a.href)"
    )
    # DuckDuckGo wraps links — extract real URL from uddg= param
    real = []
    for link in links:
        m = re.search(r"uddg=([^&]+)", link)
        if m:
            from urllib.parse import unquote
            real.append(unquote(m.group(1)))
        elif link.startswith("http"):
            real.append(link)
    return _clean_urls(real)[:num]


def _clean_urls(urls: list[str]) -> list[str]:
    """Deduplicate and strip tracking parameters."""
    seen = set()
    clean = []
    for u in urls:
        parsed = urlparse(u)
        base = f"{parsed.scheme}://{parsed.netloc}"
        if base not in seen and parsed.netloc:
            seen.add(base)
            clean.append(base)
    return clean


# ── Contact info scraper ──────────────────────────────────────────────────────

async def scrape_contact_info(url: str) -> dict:
    """
    Visit homepage + /contact + /about pages.
    Returns {email, twitter, linkedin, site_name}.
    """
    info = {"email": "", "twitter": "", "linkedin": "", "site_name": ""}

    pages_to_try = [
        url,
        url.rstrip("/") + "/contact",
        url.rstrip("/") + "/about",
        url.rstrip("/") + "/contact-us",
    ]

    combined = ""

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (compatible; ResearchBot/1.0)"
            )
        )
        page = await context.new_page()

        for page_url in pages_to_try:
            try:
                await page.goto(page_url, wait_until="domcontentloaded", timeout=12_000)
                combined += await page.content()
            except Exception:
                pass

        # Site name from <title>
        try:
            title = await page.title()
            info["site_name"] = title.strip()[:60] if title else ""
        except Exception:
            pass

        await browser.close()

    if not info["site_name"]:
        info["site_name"] = urlparse(url).netloc.replace("www.", "").split(".")[0].title()

    # Email — filter obvious non-emails
    emails = re.findall(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", combined)
    emails = [
        e for e in emails
        if not any(x in e.lower() for x in ["noreply", "example", ".png", ".jpg", "sentry", "wix"])
    ]
    if emails:
        info["email"] = emails[0]

    # Twitter/X
    tw = re.search(r'(?:twitter|x)\.com/(?!intent|share|home)([a-zA-Z0-9_]{1,50})', combined)
    if tw:
        info["twitter"] = "https://twitter.com/" + tw.group(1)

    # LinkedIn
    li = re.search(r"linkedin\.com/(?:company|in)/([a-zA-Z0-9_\-]{1,60})", combined)
    if li:
        info["linkedin"] = "https://linkedin.com/company/" + li.group(1)

    return info


# ── Write-for-us price scraper ────────────────────────────────────────────────

async def scrape_write_for_us_price(url: str) -> float | None:
    """
    Visit common write-for-us page variants and extract a dollar price.
    Returns the median sensible price, or None.
    """
    suffixes = [
        "/write-for-us", "/write-for-us/",
        "/guest-post", "/guest-post/",
        "/contribute", "/submit-article",
        "/advertise", "/sponsored-post",
    ]
    base = url.rstrip("/")
    pages_to_try = [base + s for s in suffixes]

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (compatible; OutreachBot/1.0)"
        )
        page = await context.new_page()

        for page_url in pages_to_try:
            try:
                resp = await page.goto(page_url, wait_until="domcontentloaded", timeout=10_000)
                if resp and resp.status == 200:
                    text = await page.content()
                    prices = re.findall(r"\$\s*(\d+(?:\.\d{2})?)", text)
                    candidates = [float(p) for p in prices if 20 <= float(p) <= 2000]
                    if candidates:
                        await browser.close()
                        candidates.sort()
                        return candidates[len(candidates) // 2]   # median
            except Exception:
                pass

        await browser.close()
    return None
