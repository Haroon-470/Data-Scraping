#!/usr/bin/env python3
"""
Universal Product Scraper
Dynamically discovers sitemaps and scrapes product data from e-commerce websites
"""

import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse
import json
import csv
import re
import time
from datetime import datetime
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class UniversalProductScraper:
    def __init__(self, base_url, delay=1):
        """
        Initialize scraper
        
        Args:
            base_url: Base URL of the website (e.g., 'https://example.com')
            delay: Delay between requests in seconds (be respectful!)
        """
        self.base_url = base_url.rstrip('/')
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self.product_urls = []
        self.products_data = []
        
    def discover_sitemap(self):
        """
        Auto-discover sitemap URLs by checking common locations
        """
        logger.info(f"Discovering sitemaps for {self.base_url}")
        
        # Common sitemap locations
        sitemap_paths = [
            '/sitemap.xml',
            '/sitemap_index.xml',
            '/sitemap-index.xml',
            '/sitemap1.xml',
            '/product-sitemap.xml',
            '/products-sitemap.xml',
            '/sitemap/sitemap.xml',
            '/sitemaps/sitemap.xml',
        ]
        
        discovered_sitemaps = []
        
        # First, try robots.txt
        try:
            robots_url = urljoin(self.base_url, '/robots.txt')
            response = self.session.get(robots_url, timeout=10)
            if response.status_code == 200:
                for line in response.text.split('\n'):
                    if 'Sitemap:' in line:
                        sitemap_url = line.split('Sitemap:')[1].strip()
                        discovered_sitemaps.append(sitemap_url)
                        logger.info(f"Found sitemap in robots.txt: {sitemap_url}")
        except Exception as e:
            logger.warning(f"Could not fetch robots.txt: {e}")
        
        # Try common paths
        for path in sitemap_paths:
            try:
                url = urljoin(self.base_url, path)
                response = self.session.get(url, timeout=10)
                if response.status_code == 200 and 'xml' in response.headers.get('Content-Type', ''):
                    discovered_sitemaps.append(url)
                    logger.info(f"Found sitemap: {url}")
            except:
                continue
        
        return list(set(discovered_sitemaps))  # Remove duplicates
    
    def parse_sitemap(self, sitemap_url):
        """
        Parse sitemap and extract URLs (handles both sitemap index and regular sitemaps)
        """
        logger.info(f"Parsing sitemap: {sitemap_url}")
        
        try:
            response = self.session.get(sitemap_url, timeout=30)
            xml_content = response.content
            
            root = ET.fromstring(xml_content)
            
            # Define all possible namespaces
            namespaces = {
                'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9',
                'image': 'http://www.google.com/schemas/sitemap-image/1.1',
                'xhtml': 'http://www.w3.org/1999/xhtml'
            }
            
            urls = []
            
            # Check if it's a sitemap index
            sitemaps = root.findall('.//ns:sitemap', namespaces)
            if sitemaps:
                logger.info(f"Found sitemap index with {len(sitemaps)} sitemaps")
                for sitemap in sitemaps:
                    loc = sitemap.find('ns:loc', namespaces)
                    if loc is not None:
                        # Recursively parse sub-sitemaps
                        sub_urls = self.parse_sitemap(loc.text)
                        urls.extend(sub_urls)
                        time.sleep(self.delay)
            else:
                # It's a regular sitemap - extract URLs
                for url_elem in root.findall('.//ns:url', namespaces):
                    url_data = {}
                    
                    # Extract URL
                    loc = url_elem.find('ns:loc', namespaces)
                    if loc is not None:
                        url_data['url'] = loc.text
                    
                    # Extract metadata
                    lastmod = url_elem.find('ns:lastmod', namespaces)
                    if lastmod is not None:
                        url_data['lastmod'] = lastmod.text
                    
                    priority = url_elem.find('ns:priority', namespaces)
                    if priority is not None:
                        url_data['priority'] = priority.text
                    
                    # Extract image data if present
                    images = url_elem.findall('.//image:image', namespaces)
                    if images:
                        url_data['images'] = []
                        for img in images:
                            img_loc = img.find('image:loc', namespaces)
                            img_title = img.find('image:title', namespaces)
                            img_caption = img.find('image:caption', namespaces)
                            
                            img_data = {}
                            if img_loc is not None:
                                img_data['url'] = img_loc.text
                            if img_title is not None:
                                img_data['title'] = img_title.text
                            if img_caption is not None:
                                img_data['caption'] = img_caption.text
                            
                            url_data['images'].append(img_data)
                    
                    if 'url' in url_data:
                        urls.append(url_data)
            
            return urls
            
        except Exception as e:
            logger.error(f"Error parsing sitemap {sitemap_url}: {e}")
            return []
    
    def is_product_url(self, url):
        """
        Determine if a URL is likely a product page
        """
        product_indicators = [
            '/product/', '/products/', '/item/', '/items/',
            '/p/', '/pd/', '/shop/', '/buy/',
            '-p-', '_p_', '/detail/', '/details/'
        ]
        
        url_lower = url.lower()
        
        # Check for product indicators in URL
        for indicator in product_indicators:
            if indicator in url_lower:
                return True
        
        # Check for product ID patterns (common in e-commerce)
        if re.search(r'/\w+\d+\.html?$', url_lower):
            return True
        if re.search(r'/[a-z0-9-]+/[a-z0-9-]+\.(html?|php)$', url_lower):
            return True
        
        return False
    
    def extract_product_data(self, url, metadata=None):
        """
        Dynamically extract product data from a product page
        """
        logger.info(f"Scraping product: {url}")
        
        try:
            response = self.session.get(url, timeout=30)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            product_data = {
                'url': url,
                'scraped_at': datetime.now().isoformat()
            }
            
            # Add metadata from sitemap if available
            if metadata:
                if 'images' in metadata:
                    product_data['sitemap_images'] = metadata['images']
                if 'lastmod' in metadata:
                    product_data['last_modified'] = metadata['lastmod']
            
            # Extract title (try multiple methods)
            title = None
            # Method 1: og:title
            og_title = soup.find('meta', property='og:title')
            if og_title:
                title = og_title.get('content')
            # Method 2: h1
            if not title:
                h1 = soup.find('h1')
                if h1:
                    title = h1.get_text(strip=True)
            # Method 3: title tag
            if not title:
                title_tag = soup.find('title')
                if title_tag:
                    title = title_tag.get_text(strip=True)
            
            product_data['title'] = title
            
            # Extract price (try multiple patterns)
            price = None
            price_patterns = [
                # Look for common price selectors
                {'class': re.compile(r'price', re.I)},
                {'itemprop': 'price'},
                {'class': re.compile(r'product-price', re.I)},
                {'class': re.compile(r'sale', re.I)},
            ]
            
            for pattern in price_patterns:
                price_elem = soup.find(['span', 'div', 'p'], pattern)
                if price_elem:
                    price_text = price_elem.get_text(strip=True)
                    # Extract numeric price
                    price_match = re.search(r'[\d,]+\.?\d*', price_text)
                    if price_match:
                        price = price_match.group()
                        break
            
            # Also check meta tags for price
            if not price:
                price_meta = soup.find('meta', property='product:price:amount')
                if price_meta:
                    price = price_meta.get('content')
            
            product_data['price'] = price
            
            # Extract currency
            currency = None
            currency_meta = soup.find('meta', property='product:price:currency')
            if currency_meta:
                currency = currency_meta.get('content')
            else:
                # Try to detect from price text
                if price:
                    price_elem = soup.find(['span', 'div', 'p'], text=re.compile(r'[\$£€₹Rs]'))
                    if price_elem:
                        currency_match = re.search(r'[\$£€₹]|Rs\.?', price_elem.get_text())
                        if currency_match:
                            currency = currency_match.group()
            
            product_data['currency'] = currency
            
            # Extract description
            description = None
            desc_meta = soup.find('meta', {'name': 'description'}) or soup.find('meta', property='og:description')
            if desc_meta:
                description = desc_meta.get('content')
            else:
                # Look for product description div
                desc_div = soup.find(['div', 'p'], class_=re.compile(r'description', re.I))
                if desc_div:
                    description = desc_div.get_text(strip=True)[:500]  # Limit length
            
            product_data['description'] = description
            
            # Extract images
            images = []
            
            # Method 1: og:image
            og_image = soup.find('meta', property='og:image')
            if og_image:
                images.append(og_image.get('content'))
            
            # Method 2: Look for product images
            img_tags = soup.find_all('img', class_=re.compile(r'product|gallery|main', re.I))
            for img in img_tags[:5]:  # Limit to 5 images
                src = img.get('src') or img.get('data-src')
                if src:
                    full_url = urljoin(url, src)
                    if full_url not in images:
                        images.append(full_url)
            
            product_data['images'] = images
            
            # Extract SKU/Product ID
            sku = None
            sku_meta = soup.find('meta', property='product:retailer_item_id')
            if sku_meta:
                sku = sku_meta.get('content')
            else:
                # Look in the URL or page
                sku_match = re.search(r'sku[=:]([A-Z0-9-]+)', response.text, re.I)
                if sku_match:
                    sku = sku_match.group(1)
            
            product_data['sku'] = sku
            
            # Extract availability
            availability = None
            avail_meta = soup.find('meta', property='product:availability')
            if avail_meta:
                availability = avail_meta.get('content')
            else:
                # Look for stock status
                stock_elem = soup.find(text=re.compile(r'in stock|out of stock|available', re.I))
                if stock_elem:
                    availability = stock_elem.strip()
            
            product_data['availability'] = availability
            
            # Extract brand
            brand = None
            brand_meta = soup.find('meta', property='product:brand')
            if brand_meta:
                brand = brand_meta.get('content')
            
            product_data['brand'] = brand
            
            # Extract categories
            categories = []
            breadcrumb = soup.find(['nav', 'div'], class_=re.compile(r'breadcrumb', re.I))
            if breadcrumb:
                links = breadcrumb.find_all('a')
                categories = [link.get_text(strip=True) for link in links]
            
            product_data['categories'] = categories
            
            # Extract structured data (JSON-LD)
            json_ld = soup.find('script', type='application/ld+json')
            if json_ld:
                try:
                    structured_data = json.loads(json_ld.string)
                    product_data['structured_data'] = structured_data
                except:
                    pass
            
            return product_data
            
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return None
    
    def scrape_products(self, max_products=None, filter_products=True):
        """
        Main scraping workflow
        """
        logger.info("Starting product scraping workflow")
        
        # Step 1: Discover sitemaps
        sitemaps = self.discover_sitemap()
        if not sitemaps:
            logger.error("No sitemaps found!")
            return []
        
        # Step 2: Parse sitemaps and extract URLs
        all_urls = []
        for sitemap_url in sitemaps:
            urls = self.parse_sitemap(sitemap_url)
            all_urls.extend(urls)
            time.sleep(self.delay)
        
        logger.info(f"Found {len(all_urls)} total URLs")
        
        # Step 3: Filter product URLs
        if filter_products:
            product_url_data = [u for u in all_urls if self.is_product_url(u.get('url', ''))]
        else:
            product_url_data = all_urls
        
        logger.info(f"Identified {len(product_url_data)} product URLs")
        
        # Step 4: Scrape product data
        if max_products:
            product_url_data = product_url_data[:max_products]
        
        for i, url_data in enumerate(product_url_data, 1):
            logger.info(f"Processing product {i}/{len(product_url_data)}")
            
            product_data = self.extract_product_data(url_data['url'], url_data)
            
            if product_data:
                self.products_data.append(product_data)
            
            time.sleep(self.delay)
        
        logger.info(f"Successfully scraped {len(self.products_data)} products")
        return self.products_data
    
    def save_to_json(self, filename='products.json'):
        """Save products to JSON"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump({
                'scraped_at': datetime.now().isoformat(),
                'total_products': len(self.products_data),
                'products': self.products_data
            }, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved {len(self.products_data)} products to {filename}")
    
    def save_to_csv(self, filename='products.csv'):
        """Save products to CSV"""
        if not self.products_data:
            logger.warning("No products to save")
            return
        
        # Flatten the data for CSV
        flattened_data = []
        for product in self.products_data:
            flat = {
                'url': product.get('url'),
                'title': product.get('title'),
                'price': product.get('price'),
                'currency': product.get('currency'),
                'description': product.get('description', '')[:200],  # Truncate
                'sku': product.get('sku'),
                'brand': product.get('brand'),
                'availability': product.get('availability'),
                'categories': ', '.join(product.get('categories', [])),
                'main_image': product.get('images', [''])[0] if product.get('images') else '',
                'image_count': len(product.get('images', [])),
                'scraped_at': product.get('scraped_at')
            }
            flattened_data.append(flat)
        
        # Write CSV
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            if flattened_data:
                writer = csv.DictWriter(f, fieldnames=flattened_data[0].keys())
                writer.writeheader()
                writer.writerows(flattened_data)
        
        logger.info(f"Saved {len(flattened_data)} products to {filename}")


def main():
    """
    Example usage
    """
    # Get website URL from user
    print("=" * 60)
    print("Universal Product Scraper")
    print("=" * 60)
    
    website_url = input("\nEnter website URL (e.g., https://www.apple.com): ").strip()
    
    if not website_url.startswith('http'):
        website_url = 'https://' + website_url
    
    max_products = input("Max products to scrape (press Enter for all): ").strip()
    max_products = int(max_products) if max_products else None
    
    delay = input("Delay between requests in seconds (default 1): ").strip()
    delay = float(delay) if delay else 1
    
    # Create scraper
    scraper = UniversalProductScraper(website_url, delay=delay)
    
    # Scrape products
    print("\n" + "=" * 60)
    products = scraper.scrape_products(max_products=max_products)
    
    if products:
        # Save results
        print("\n" + "=" * 60)
        scraper.save_to_json()
        scraper.save_to_csv()
        
        print("\n✓ Scraping complete!")
        print(f"  Total products: {len(products)}")
        print(f"  Files created: products.json, products.csv")
    else:
        print("\n✗ No products were scraped")


if __name__ == "__main__":
    main()