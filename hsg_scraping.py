import asyncio
import pandas as pd
import random
import time
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

BASE_URL = "https://harriscarcare.com"

COLLECTION_PATHS = [
    "/collections/all",
    "/collections/best-sellers",
    "/collections/car_exterior_care",
    "/collections/car_care_interior",
    "/collections/professional_detailing_car_care",
    "/collections/car-care-kit",
]

async def auto_scroll(page, max_scrolls=30):
    """Scroll slowly to load all products"""
    print("   Scrolling to load all products...")
    for _ in range(max_scrolls):
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(random.uniform(1.0, 1.8))
        
        # Check if new content loaded
        current_height = await page.evaluate("document.body.scrollHeight")
        if _ % 8 == 0:  # occasional longer pause
            await asyncio.sleep(1)


async def get_product_urls():
    product_urls = []
    print("🚀 Starting Playwright browser to collect product URLs...")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        for path in COLLECTION_PATHS:
            url = BASE_URL + path
            print(f"📂 Scraping collection: {url}")

            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(2)

                await auto_scroll(page)

                # Extract all product links
                links = await page.locator('a[href*="/products/"]').all()

                current_count = len(product_urls)
                for link in links:
                    href = await link.get_attribute("href")
                    if href and "/products/" in href:
                        clean_url = href.split("?")[0].split("#")[0]
                        full_url = BASE_URL + clean_url if not clean_url.startswith("http") else clean_url
                        if full_url not in product_urls:
                            product_urls.append(full_url)

                print(f"   → Found {len(product_urls) - current_count} new products | Total: {len(product_urls)}")

            except Exception as e:
                print(f"   ❌ Error on {url}: {e}")

            await asyncio.sleep(random.uniform(2, 3.5))

        await browser.close()

    product_urls = list(dict.fromkeys(product_urls))  # remove duplicates
    print(f"\n✅ Total unique product URLs collected: {len(product_urls)}\n")
    return product_urls


async def scrape_product(page, url):
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=25000)
        await page.wait_for_selector("h1", timeout=15000)

        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")

        title = soup.find("h1")
        title_text = title.get_text(strip=True) if title else None

        # Price
        price = None
        price_tag = soup.find("span", class_=lambda x: x and ("price" in str(x).lower()))
        if price_tag:
            price = price_tag.get_text(strip=True)

        # Description + "Includes" section
        description = ""
        desc_div = soup.find("div", class_=lambda x: x and ("description" in str(x).lower() or "product-description" in str(x).lower()))
        if desc_div:
            description = desc_div.get_text(separator=" ", strip=True)

        product = {
            "title": title_text,
            "price": price,
            "description": description[:3000],   # limit size
            "url": url,
            "vendor": "Harris Car Care",
            "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        return product

    except Exception as e:
        print(f"❌ Failed to scrape {url}: {e}")
        return None


async def main(limit=80):          # Change to None for full scrape
    product_urls = await get_product_urls()

    if limit and len(product_urls) > limit:
        product_urls = product_urls[:limit]
        print(f"🔍 Limiting scrape to first {limit} products for testing.\n")

    products_data = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        page = await context.new_page()

        for i, url in enumerate(product_urls, 1):
            product = await scrape_product(page, url)
            if product:
                products_data.append(product)
                print(f"[{i}/{len(product_urls)}] ✓ {product['title'][:70]}...")

            await asyncio.sleep(random.uniform(1.5, 3.0))

        await browser.close()

    # Save to CSV
    df = pd.DataFrame(products_data)
    timestamp = time.strftime("%Y%m%d_%H%M")
    filename = f"harris_carcare_products_{timestamp}.csv"
    
    df.to_csv(filename, index=False, encoding='utf-8')
    print(f"\n🎉 Done! Scraped {len(products_data)} products → Saved as: {filename}")


if __name__ == "__main__":
    asyncio.run(main(limit=100))   # Set limit=None when you want everything