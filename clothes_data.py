import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random

BASE_URL = "https://jildcraft.com"
SITEMAP_URL = f"{BASE_URL}/sitemap.xml"
#SITEMAP_URL = "https://hsxtech.net/sitemap_index.xml"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json,text/html",
    "Accept-Language": "en-US,en;q=0.9"
}

session = requests.Session()
session.headers.update(HEADERS)


# ✅ Step 1: Get clean product URLs
def get_product_urls():
    print("Fetching main sitemap...")
    res = session.get(SITEMAP_URL)
    soup = BeautifulSoup(res.text, "xml")

    product_sitemaps = [
        loc.text for loc in soup.find_all("loc")
        if "sitemap_products" in loc.text
    ]

    product_urls = []

    for sitemap_url in product_sitemaps:
        print(f"Fetching: {sitemap_url}")
        res = session.get(sitemap_url)
        sub_soup = BeautifulSoup(res.text, "xml")

        for loc in sub_soup.find_all("loc"):
            url = loc.text

            # ✅ Only real product pages
            if "/products/" in url and "cdn.shopify.com" not in url:
                product_urls.append(url)

    print(f"Total clean product URLs: {len(product_urls)}")
    return product_urls


# ✅ Step 2: Fetch product data via JSON API
def scrape_product(url):
    try:
        handle = url.split("/")[-1]
        json_url = f"{BASE_URL}/products/{handle}.json"

        res = session.get(json_url)

        if res.status_code != 200:
            print(f"❌ Failed JSON: {url}")
            return None

        data = res.json().get("product", {})

        if not data:
            print(f"❌ Empty data: {url}")
            return None

        product = {
            "title": data.get("title"),
            "description": clean_html(data.get("body_html", "")),
            "vendor": data.get("vendor"),
            "product_type": data.get("product_type"),
            "created_at": data.get("created_at"),
            "price": data["variants"][0]["price"] if data.get("variants") else None,
            "url": url
        }

        return product

    except Exception as e:
        print(f"❌ Error: {url} → {e}")
        return None


# ✅ Step 3: Clean HTML
def clean_html(text):
    return BeautifulSoup(text, "html.parser").get_text(separator=" ").strip()


# ✅ Step 4: Main runner
def run_scraper(limit=None):
    product_urls = get_product_urls()

    if limit:
        product_urls = product_urls[:limit]
        print(f"🔍 Testing with first {limit} products")
    all_products = []

    for i, url in enumerate(product_urls):
        print(f"[{i+1}/{len(product_urls)}] {url}")

        product = scrape_product(url)

        if product:
            all_products.append(product)

        # ✅ Safe delay
        time.sleep(random.uniform(0.5, 1.5))

    # Save data
    df = pd.DataFrame(all_products)
    df.to_csv("jildcraft_products.csv", index=False)

    print("\n✅ Done! Saved to jildcraft_products.csv")


if __name__ == "__main__":
    run_scraper(limit=100)  # Set limit for testing, remove for full run