import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random

BASE_URL = "https://pk.sapphireonline.pk"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9"
}

session = requests.Session()
session.headers.update(HEADERS)


# ✅ Step 1: Get all product URLs from Sapphire's custom sitemap
def get_product_urls():
    print("Fetching Sapphire sitemap...")

    # Sapphire uses custom sitemap format → sitemap_0-product.xml
    sitemap_url = f"{BASE_URL}/sitemap_0-product.xml"
    res = session.get(sitemap_url)
    soup = BeautifulSoup(res.content, "xml")

    product_urls = []

    for url_tag in soup.find_all("url"):
        loc = url_tag.find("loc")
        if loc:
            url = loc.text.strip()
            # Only grab actual product pages (.html)
            if "/products/" in url and url.endswith(".html"):
                product_urls.append(url)

    print(f"✅ Total product URLs found: {len(product_urls)}")
    return product_urls


# ✅ Step 2: Scrape individual product page (HTML — no JSON API on Sapphire)
def scrape_product(url):
    try:
        res = session.get(url, timeout=10)

        if res.status_code != 200:
            print(f"❌ Failed: {url}")
            return None

        soup = BeautifulSoup(res.text, "html.parser")

        # Extract data — inspect page to confirm class names
        title       = get_text(soup, ["h1", "h1.product-name", "h1.product-title"])
        price       = get_text(soup, ["span.price", "div.price", "span.product-price"])
        description = get_text(soup, ["div.product-description", "div.description", "div.product-details"])
        category    = get_text(soup, ["span.product-category", "div.breadcrumb", "nav.breadcrumb"])
        image       = get_image(soup)

        product = {
            "title":       title,
            "price":       price,
            "description": description,
            "category":    category,
            "image_url":   image,
            "url":         url
        }

        print(f"✅ {title} — {price}")
        return product

    except Exception as e:
        print(f"❌ Error: {url} → {e}")
        return None


# ✅ Helper: Try multiple selectors and return first match
def get_text(soup, selectors):
    for selector in selectors:
        tag = soup.select_one(selector)
        if tag:
            return tag.get_text(separator=" ").strip()
    return ""


# ✅ Helper: Get main product image
def get_image(soup):
    # Try og:image first (most reliable)
    og = soup.find("meta", property="og:image")
    if og:
        return og.get("content", "")

    # Fallback to first product image
    img = soup.select_one("img.product-image, div.product-image img, img.primary-image")
    if img:
        return img.get("src", "")

    return ""


# ✅ Helper: Clean HTML tags from text
def clean_html(text):
    return BeautifulSoup(text, "html.parser").get_text(separator=" ").strip()


# ✅ Step 3: Main runner
def run_scraper(limit=None):
    product_urls = get_product_urls()

    # Optional limit for testing
    if limit:
        product_urls = product_urls[:limit]
        print(f"🔍 Testing with first {limit} products")

    all_products = []

    for i, url in enumerate(product_urls):
        print(f"[{i+1}/{len(product_urls)}] Scraping: {url}")

        product = scrape_product(url)

        if product:
            all_products.append(product)

        # Polite delay
        time.sleep(random.uniform(1, 2))

    # Save to CSV
    df = pd.DataFrame(all_products)
    df.to_csv("sapphire_products.csv", index=False)
    print(f"\n✅ Done! {len(all_products)} products saved to sapphire_products.csv")


if __name__ == "__main__":
    # Test with 10 products first → then remove limit for full scrape
    run_scraper(limit=10)