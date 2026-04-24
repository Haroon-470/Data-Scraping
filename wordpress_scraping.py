import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random

BASE_URL = "https://hsxtech.net"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
}

session = requests.Session()
session.headers.update(HEADERS)


# ✅ Step 1: Get sitemap index → then extract all URLs from each sub-sitemap
def get_urls():
    sitemap_url = f"{BASE_URL}/sitemap.xml"
    res = session.get(sitemap_url)
    
    # ✅ Fix: use xml parser
    soup = BeautifulSoup(res.content, "xml")

    # These are sub-sitemaps like post-sitemap.xml, page-sitemap.xml etc
    sub_sitemaps = [loc.text for loc in soup.find_all("loc")]
    print(f"Found {len(sub_sitemaps)} sub-sitemaps: {sub_sitemaps}")

    all_urls = []

    # ✅ Fix: go inside each sub-sitemap and extract actual page URLs
    for sub in sub_sitemaps:
        print(f"Reading: {sub}")
        r = session.get(sub)
        sub_soup = BeautifulSoup(r.content, "xml")
        
        urls = [loc.text for loc in sub_soup.find_all("loc")]
        print(f"  → {len(urls)} URLs found")
        all_urls.extend(urls)

    print(f"\n✅ Total URLs to scrape: {len(all_urls)}")
    return all_urls


# ✅ Step 2: Scrape single page
def scrape_page(url):
    try:
        res = session.get(url, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")

        # Title
        title = ""
        for sel in ["h1.entry-title", "h1.post-title", "h1"]:
            tag = soup.select_one(sel)
            if tag:
                title = tag.get_text(strip=True)
                break

        # Content
        content = ""
        for sel in ["div.entry-content", "div.post-content", "article", "div.content"]:
            tag = soup.select_one(sel)
            if tag:
                for noise in tag(["script", "style", "nav", "footer"]):
                    noise.decompose()
                content = tag.get_text(separator=" ", strip=True)
                break

        # Category
        category = ""
        for sel in ["span.cat-links a", "a[rel='category tag']", "div.post-categories a"]:
            tag = soup.select_one(sel)
            if tag:
                category = tag.get_text(strip=True)
                break

        # Date
        date = ""
        for sel in ["time.entry-date", "time.published", "span.date"]:
            tag = soup.select_one(sel)
            if tag:
                date = tag.get("datetime", tag.get_text(strip=True))
                break

        print(f"✅ {title}")

        return {
            "title":    title,
            "category": category,
            "date":     date,
            "content":  content,
            "url":      url
        }

    except Exception as e:
        print(f"❌ Error: {url} → {e}")
        return None


# ✅ Step 3: Main
def run_scraper(limit=None):
    urls = get_urls()

    if limit:
        urls = urls[:limit]
        print(f"Testing with {limit} URLs")

    all_data = []

    for i, url in enumerate(urls):
        print(f"[{i+1}/{len(urls)}] {url}")
        data = scrape_page(url)
        if data:
            all_data.append(data)
        time.sleep(random.uniform(1, 2))

    df = pd.DataFrame(all_data)
    df.to_csv("hsxtech_data.csv", index=False)
    print(f"\n✅ Done! {len(all_data)} pages saved.")


if __name__ == "__main__":
    run_scraper(limit=10)  # remove limit for full scrape