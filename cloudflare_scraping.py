"""
Cloudflare bypass scraper using curl_cffi.
Install: uv add curl_cffi beautifulsoup4 lxml

curl_cffi mimics a real Chrome TLS fingerprint at the socket level,
which is what Cloudflare's "Just a moment" challenge actually checks.
Playwright fails because headless Chromium has a different TLS fingerprint
than real Chrome, and Cloudflare detects that before the page even loads.
"""

from curl_cffi import requests as cffi_requests
from bs4 import BeautifulSoup

SITEMAP_URL = "https://dawnbread.com.pk/sitemap_index.xml"

HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}


def fetch(url: str) -> str | None:
    """
    Fetch a URL impersonating Chrome 120.
    curl_cffi sends the exact same TLS ClientHello as a real Chrome browser,
    so Cloudflare sees a legitimate fingerprint and serves the content directly.
    """
    print(f"🚀 Fetching: {url}")
    try:
        resp = cffi_requests.get(
            url,
            headers=HEADERS,
            impersonate="chrome120",   # TLS + HTTP/2 fingerprint of Chrome 120
            timeout=30,
            allow_redirects=True,
        )
        resp.raise_for_status()
        print(f"✅ HTTP {resp.status_code} — {len(resp.text)} chars received")
        return resp.text
    except Exception as e:
        print(f"❌ Request failed: {e}")
        return None


def is_challenge_page(html: str) -> bool:
    signals = ["just a moment", "checking your browser", "enable javascript and cookies"]
    lower = html.lower()
    return any(s in lower for s in signals)


def parse_sitemap_index(html: str) -> list[str]:
    """Parse <loc> tags from a sitemap index XML (served inside HTML by browser)."""
    soup = BeautifulSoup(html, "lxml-xml")
    links = [loc.get_text(strip=True) for loc in soup.find_all("loc")]

    # fallback: some responses come as HTML-wrapped XML
    if not links:
        soup = BeautifulSoup(html, "html.parser")
        links = [loc.get_text(strip=True) for loc in soup.find_all("loc")]

    return links


def scrape_product_urls(product_sitemap_url: str) -> list[str]:
    """Fetch a product sitemap and return all product URLs."""
    html = fetch(product_sitemap_url)
    if not html:
        return []
    return parse_sitemap_index(html)


def main():
    # Step 1: fetch the sitemap index
    html = fetch(SITEMAP_URL)
    if not html:
        return

    if is_challenge_page(html):
        print("❌ Still hitting Cloudflare challenge.")
        print("   Try changing impersonate= to 'chrome110' or 'safari17_0'")
        print(html[:600])
        return

    # Step 2: parse sitemap index
    links = parse_sitemap_index(html)
    if not links:
        print("🕵️ No <loc> tags found in sitemap index.")
        print(html[:600])
        return

    print(f"\n📋 Sitemap index contains {len(links)} sitemaps:\n")
    for link in links:
        print(f"   {link}")

    # Step 3: drill into product sitemaps
    product_sitemaps = [l for l in links if "product" in l.lower()]
    print(f"\n🛍️  Found {len(product_sitemaps)} product sitemap(s). Fetching product URLs...\n")

    all_products = []
    for sitemap_url in product_sitemaps:
        urls = scrape_product_urls(sitemap_url)
        print(f"   {sitemap_url} → {len(urls)} products")
        all_products.extend(urls)

    print(f"\n✅ Total product URLs collected: {len(all_products)}")

    if all_products:
        out_file = "product_urls.txt"
        with open(out_file, "w") as f:
            f.write("\n".join(all_products))
        print(f"💾 Saved to {out_file}")

    return all_products


if __name__ == "__main__":
    main()