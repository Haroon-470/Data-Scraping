import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
from tenacity import retry, stop_after_attempt, wait_random

# =========================
# CONFIG
# =========================
BASE_URL = "https://hsxtech.net"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json,text/html",
    "Accept-Language": "en-US,en;q=0.9"
}


session = requests.Session()
session.headers.update(HEADERS)


# =========================
# RETRY LOGIC
# =========================
@retry(stop=stop_after_attempt(3), wait=wait_random(1, 3))
def safe_get(url, **kwargs):
    res = session.get(url, timeout=10, **kwargs)
    res.raise_for_status()
    return res


# =========================
# DETECTION
# =========================
def is_wordpress():
    try:
        res = safe_get(BASE_URL + "/wp-json/")
        return res.status_code == 200
    except:
        return False


def has_woo_api():
    try:
        res = safe_get(BASE_URL + "/wp-json/wc/store/products")
        return res.status_code == 200
    except:
        return False


# =========================
# METHOD 1: API (BEST)
# =========================
def scrape_api(limit=50):
    print("🚀 Using WooCommerce API")

    url = f"{BASE_URL}/wp-json/wc/store/products"
    page = 1
    products = []

    while len(products) < limit:
        params = {"per_page": 20, "page": page}
        res = safe_get(url, params=params)
        data = res.json()

        if not data:
            break

        for item in data:
            products.append({
                "title": item.get("name"),
                "price": item.get("prices", {}).get("price"),
                "currency": item.get("prices", {}).get("currency_code"),
                "description": BeautifulSoup(item.get("description", ""), "html.parser").get_text(),
                "sku": item.get("sku"),
                "images": [img["src"] for img in item.get("images", [])],
                "categories": [c["name"] for c in item.get("categories", [])],
                "url": item.get("permalink")
            })

            if len(products) >= limit:
                break

        page += 1

    return products


# =========================
# METHOD 2: SITEMAP
# =========================
def get_product_urls():
    print("📍 Fetching sitemap...")

    sitemap_url = BASE_URL + "/sitemap_index.xml"

    try:
        res = safe_get(sitemap_url)
    except:
        print("❌ Sitemap not found")
        return []

    soup = BeautifulSoup(res.text, "xml")

    product_sitemaps = [
        loc.text for loc in soup.find_all("loc")
        if "product" in loc.text
    ]

    urls = []

    for sm in product_sitemaps:
        res = safe_get(sm)
        sub = BeautifulSoup(res.text, "xml")

        for loc in sub.find_all("loc"):
            urls.append(loc.text)

    print(f"✅ Found {len(urls)} product URLs")
    return urls


# =========================
# METHOD 3: HTML SCRAPER
# =========================
def scrape_html(url):
    try:
        res = safe_get(url)
        soup = BeautifulSoup(res.text, "html.parser")

        title = soup.find("h1")

        price = soup.select_one(".price")
        desc = soup.select_one(".woocommerce-product-details__short-description")

        # images
        images = []
        for img in soup.select(".woocommerce-product-gallery img"):
            src = img.get("src")
            if src:
                images.append(src)

        return {
            "title": title.get_text(strip=True) if title else None,
            "price": price.get_text(strip=True) if price else None,
            "currency": None,
            "description": desc.get_text(strip=True) if desc else None,
            "sku": None,
            "images": images,
            "categories": None,
            "url": url
        }

    except Exception as e:
        print(f"❌ Error scraping {url}: {e}")
        return None


# =========================
# MAIN PIPELINE
# =========================
def run_scraper(limit=50):
    print("🔍 Starting scraper...\n")

    if not is_wordpress():
        print("❌ Not a WordPress site")
        return

    print("✅ WordPress detected")

    # Step 1: Try API
    if has_woo_api():
        products = scrape_api(limit)

    else:
        print("⚠️ API not available, using sitemap...")
        urls = get_product_urls()

        if not urls:
            print("❌ No products found")
            return

        products = []

        for i, url in enumerate(urls[:limit]):
            print(f"[{i+1}] {url}")
            product = scrape_html(url)

            if product:
                products.append(product)

            time.sleep(random.uniform(1, 2))

    # =========================
    # SAVE DATA
    # =========================
    df = pd.DataFrame(products)
    df.to_csv("wordpress_products.csv", index=False)

    print("\n✅ Done! Saved to wordpress_products.csv")
if __name__ == "__main__":
    run_scraper(limit=20)