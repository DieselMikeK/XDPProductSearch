"""
Web scraping utilities for manufacturer and competitor sites.
Uses requests + BeautifulSoup4 for HTML parsing.
Can use Selenium for JavaScript-rendered content (like image slideshows).
"""

import json
import os
import re
import requests
import time
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

# Try to import Selenium (optional)
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from webdriver_manager.chrome import ChromeDriverManager
    SELENIUM_AVAILABLE = True
    print("[SCRAPER] Selenium successfully loaded - JavaScript-rendered content will be extracted")
except ImportError as e:
    SELENIUM_AVAILABLE = False
    print(f"[SCRAPER] Selenium not available: {e}. JavaScript-rendered content may not be extracted.")
except Exception as e:
    SELENIUM_AVAILABLE = False
    print(f"[SCRAPER] Selenium import error: {e}. JavaScript-rendered content may not be extracted.")


# Configure requests with a user agent to avoid blocks
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# Timeout for requests
TIMEOUT = 15


def create_selenium_driver():
    """
    Create a headless Chrome WebDriver for Selenium scraping.

    Returns:
        WebDriver instance
    """
    if not SELENIUM_AVAILABLE:
        raise RuntimeError("Selenium is not available")

    # Configure Chrome options
    chrome_options = Options()
    chrome_options.add_argument("--headless")  # Run in background
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument(f"user-agent={HEADERS['User-Agent']}")

    # Create service with ChromeDriverManager
    service = Service(ChromeDriverManager().install())

    # Create driver
    driver = webdriver.Chrome(service=service, options=chrome_options)
    driver.set_page_load_timeout(30)

    return driver


def load_vendors_config(config_path):
    """
    Load vendor configuration from JSON file.

    Args:
        config_path: Path to vendors.json

    Returns:
        List of vendor dictionaries
    """
    if not os.path.exists(config_path):
        return []

    with open(config_path, 'r') as f:
        return json.load(f)


def scrape_product_data(config_path, manufacturer, sku):
    """
    Scrape product data from manufacturer and competitor sites.

    Args:
        config_path: Path to vendors.json
        manufacturer: Manufacturer name
        sku: Product SKU

    Returns:
        Dictionary containing scraped data from all sources
    """
    vendors = load_vendors_config(config_path)

    result = {
        "manufacturer_data": {},
        "competitor_data": [],
        "debug_info": {
            "config_path": config_path,
            "vendors_loaded": len(vendors),
            "manufacturer_searched": manufacturer
        }
    }

    # Find manufacturer vendor - use flexible matching
    manufacturer_vendor = None
    for vendor in vendors:
        if vendor["type"] == "manufacturer":
            # Try exact match first
            if vendor["name"].upper() == manufacturer.upper():
                manufacturer_vendor = vendor
                break
            # Try partial match (manufacturer contains vendor name or vice versa)
            if (vendor["name"].upper() in manufacturer.upper() or
                manufacturer.upper() in vendor["name"].upper()):
                manufacturer_vendor = vendor
                result["debug_info"]["matched_vendor"] = vendor["name"]
                break

    if not manufacturer_vendor:
        result["manufacturer_data"] = {
            "error": f"No vendor configuration found for manufacturer '{manufacturer}'. "
                    f"Please add it to config/vendors.json. "
                    f"Available manufacturers: {', '.join([v['name'] for v in vendors if v['type'] == 'manufacturer'])}"
        }
    else:
        # Scrape manufacturer site
        result["manufacturer_data"] = scrape_manufacturer_site(manufacturer_vendor, sku)

    # Scrape competitor sites
    for vendor in vendors:
        if vendor["type"] == "competitor":
            competitor_data = scrape_competitor_site(vendor, sku)
            result["competitor_data"].append(competitor_data)

    return result


def scrape_manufacturer_site(vendor, sku):
    """
    Scrape the manufacturer's product page.
    Uses Selenium if available to handle JavaScript-rendered content (like image slideshows).

    Args:
        vendor: Vendor configuration dict
        sku: Product SKU

    Returns:
        Dictionary with manufacturer product data
    """
    result = {
        "vendor_name": vendor["name"],
        "search_url": vendor["search_url_template"].format(query=sku),
        "product_url": None,
        "title": None,
        "description": None,
        "fitment_html": None,
        "image_urls": [],
        "manufacturer_price": None,
        "error": None
    }

    driver = None

    try:
        # Step 1: Search for product (use requests for search page)
        print(f"[SCRAPER] Searching {vendor['name']}: {result['search_url']}")
        search_response = requests.get(result["search_url"], headers=HEADERS, timeout=TIMEOUT)
        search_response.raise_for_status()
        print(f"[SCRAPER] Got response, status: {search_response.status_code}")
        search_soup = BeautifulSoup(search_response.text, 'html.parser')

        # Step 2: Find product link
        product_url = find_product_link(
            search_soup,
            vendor["base_url"],
            sku,
            vendor.get("product_page_hint", "")
        )

        if not product_url:
            result["error"] = "Product link not found in search results"
            print(f"[SCRAPER] {result['error']}")
            return result

        result["product_url"] = product_url
        print(f"[SCRAPER] Found product page: {product_url}")

        # Step 3: Scrape product page with Selenium if available (for JS-rendered content)
        if SELENIUM_AVAILABLE:
            print("[SCRAPER] Using Selenium to render JavaScript content...")
            driver = create_selenium_driver()

            # Load product page
            driver.get(product_url)

            # Wait for page to load and JavaScript to render images
            # Look for common slideshow/gallery elements
            print("[SCRAPER] Waiting for slideshow images to load...")
            time.sleep(3)  # Give JavaScript time to populate images

            # Try to wait for specific elements (common slideshow patterns)
            try:
                WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "img[src*='cdn'], img[data-src], .slideshow img, .gallery img, .product-image img"))
                )
            except:
                pass  # Continue even if specific elements not found

            # Get rendered HTML
            page_source = driver.page_source
            product_soup = BeautifulSoup(page_source, 'html.parser')

            # Extract data
            result["title"] = extract_title(product_soup)
            result["description"] = extract_description(product_soup)
            result["fitment_html"] = extract_fitment(product_soup)
            result["image_urls"] = extract_images_selenium(driver, vendor["base_url"])  # Use Selenium-aware extraction
            result["manufacturer_price"] = extract_price(product_soup)

        else:
            # Fallback to requests + BeautifulSoup
            print("[SCRAPER] Using BeautifulSoup (JavaScript content may not be available)")
            product_response = requests.get(product_url, headers=HEADERS, timeout=TIMEOUT)
            product_response.raise_for_status()
            product_soup = BeautifulSoup(product_response.text, 'html.parser')

            # Extract data
            result["title"] = extract_title(product_soup)
            result["description"] = extract_description(product_soup)
            result["fitment_html"] = extract_fitment(product_soup)
            result["image_urls"] = extract_images(product_soup, vendor["base_url"])
            result["manufacturer_price"] = extract_price(product_soup)

        print(f"[SCRAPER] Extracted title: {result['title']}")
        print(f"[SCRAPER] Found {len(result['image_urls'])} images")

    except requests.RequestException as e:
        result["error"] = f"Network error: {str(e)}"
        print(f"[SCRAPER ERROR] {result['error']}")
    except Exception as e:
        result["error"] = f"Parsing error: {str(e)}"
        print(f"[SCRAPER ERROR] {result['error']}")
        import traceback
        traceback.print_exc()
    finally:
        # Clean up Selenium driver
        if driver:
            try:
                driver.quit()
            except:
                pass

    return result


def scrape_competitor_site(vendor, sku):
    """
    Scrape a competitor's product listing.

    Args:
        vendor: Vendor configuration dict
        sku: Product SKU

    Returns:
        Dictionary with competitor product data
    """
    result = {
        "vendor_name": vendor["name"],
        "search_url": vendor["search_url_template"].format(query=sku),
        "product_url": None,
        "title": None,
        "availability": None,
        "price": None,
        "error": None
    }

    try:
        # Add a small delay to avoid rate limiting
        time.sleep(1)

        # Enhanced headers to avoid bot detection
        enhanced_headers = HEADERS.copy()
        enhanced_headers.update({
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })

        print(f"[COMPETITOR] Searching {vendor['name']}: {result['search_url']}")

        # Step 1: Search for product
        search_response = requests.get(result["search_url"], headers=enhanced_headers, timeout=TIMEOUT)
        search_response.raise_for_status()
        print(f"[COMPETITOR] Got response from {vendor['name']}, status: {search_response.status_code}")
        search_soup = BeautifulSoup(search_response.text, 'html.parser')

        # Step 2: Find product link
        product_url = find_product_link(
            search_soup,
            vendor["base_url"],
            sku,
            vendor.get("product_page_hint", "")
        )

        if not product_url:
            result["error"] = "Product not found"
            print(f"[COMPETITOR] {vendor['name']}: {result['error']}")
            return result

        result["product_url"] = product_url
        print(f"[COMPETITOR] Found product on {vendor['name']}: {product_url}")

        # Step 3: Scrape product page
        time.sleep(1)  # Small delay before fetching product page
        product_response = requests.get(product_url, headers=enhanced_headers, timeout=TIMEOUT)
        product_response.raise_for_status()
        product_soup = BeautifulSoup(product_response.text, 'html.parser')

        # Extract data
        result["title"] = extract_title(product_soup)
        result["availability"] = extract_availability(product_soup)
        result["price"] = extract_price(product_soup)

        print(f"[COMPETITOR] {vendor['name']} - Title: {result['title']}, Availability: {result['availability']}")

    except requests.HTTPError as e:
        if e.response.status_code == 403:
            result["error"] = f"Access forbidden (403) - {vendor['name']} is blocking automated requests"
            print(f"[COMPETITOR ERROR] {result['error']}")
        else:
            result["error"] = f"HTTP {e.response.status_code}: {str(e)}"
            print(f"[COMPETITOR ERROR] {result['error']}")
    except requests.RequestException as e:
        result["error"] = f"Network error: {str(e)}"
        print(f"[COMPETITOR ERROR] {result['error']}")
    except Exception as e:
        result["error"] = f"Parsing error: {str(e)}"
        print(f"[COMPETITOR ERROR] {result['error']}")

    return result


def find_product_link(soup, base_url, sku, hint):
    """
    Find a product link in search results.
    Looks for product detail pages, not category/search pages.

    Args:
        soup: BeautifulSoup object
        base_url: Base URL for the site
        sku: Product SKU to search for
        hint: Additional URL pattern hint (like "/products/")

    Returns:
        Full product URL or None
    """
    print(f"[LINK_FINDER] Looking for product link with SKU '{sku}' and hint '{hint}'")

    candidates = []

    # Look for links containing the SKU or in product sections
    for link in soup.find_all('a', href=True):
        href = link['href']
        full_url = urljoin(base_url, href)
        href_lower = href.lower()
        sku_lower = sku.lower()

        # Skip non-product links (common patterns to avoid)
        skip_patterns = ['javascript:', 'mailto:', '#', '/cart', '/checkout', '/account',
                        '/login', '/search', '/category', '/categories', '?page=', '?sort=']
        if any(pattern in href_lower for pattern in skip_patterns):
            continue

        # Priority 1: Link text or nearby text contains the SKU
        link_text = link.get_text(strip=True)
        parent_text = link.parent.get_text(strip=True) if link.parent else ""

        if sku_lower in link_text.lower() or sku_lower in parent_text.lower():
            # And the URL looks like a product page (contains hint)
            if hint and hint.lower() in href_lower:
                print(f"[LINK_FINDER] High priority match (SKU in text + hint in URL): {full_url}")
                candidates.append(('high', full_url, link_text))
                continue

        # Priority 2: SKU appears in the URL itself
        if sku_lower in href_lower and hint and hint.lower() in href_lower:
            print(f"[LINK_FINDER] Medium priority match (SKU in URL + hint): {full_url}")
            candidates.append(('medium', full_url, link_text))
            continue

        # Priority 3: URL matches the hint pattern and looks like a product detail page
        # (not just a category page like "/products/")
        if hint and hint.lower() in href_lower:
            # Make sure it's not just the category page - should have more path segments
            path_segments = href.strip('/').split('/')
            # Product detail pages usually have at least 2 segments: /products/product-name
            if len(path_segments) >= 2:
                # Additional check: product pages often have product images nearby
                parent = link.parent
                if parent and parent.find('img'):
                    print(f"[LINK_FINDER] Low priority match (hint + has image): {full_url}")
                    candidates.append(('low', full_url, link_text))

    # Return best candidate
    if candidates:
        # Sort by priority (high > medium > low) and return first
        candidates.sort(key=lambda x: {'high': 0, 'medium': 1, 'low': 2}[x[0]])
        best = candidates[0]
        print(f"[LINK_FINDER] Selected: {best[1]} (priority: {best[0]}, text: '{best[2][:50]}')")
        return best[1]

    print(f"[LINK_FINDER] No product link found")
    return None


def extract_title(soup):
    """Extract product title from page."""
    # Try <h1> first
    h1 = soup.find('h1')
    if h1:
        return h1.get_text(strip=True)

    # Try og:title meta tag
    og_title = soup.find('meta', property='og:title')
    if og_title and og_title.get('content'):
        return og_title['content'].strip()

    # Try <title> tag
    title = soup.find('title')
    if title:
        return title.get_text(strip=True)

    return None


def extract_description(soup):
    """Extract product description from page."""
    print("[DESCRIPTION] Starting description extraction...")

    # Common description container classes/IDs (in order of preference)
    selectors = [
        {'class': re.compile(r'product[_-]?description', re.I)},
        {'id': re.compile(r'product[_-]?description', re.I)},
        {'class': re.compile(r'(description|desc)', re.I)},
        {'id': re.compile(r'(description|desc)', re.I)},
        {'itemprop': 'description'},
        {'class': re.compile(r'product[_-]?(details|info|content)', re.I)},
        {'id': re.compile(r'product[_-]?(details|info|content)', re.I)}
    ]

    for selector in selectors:
        containers = soup.find_all(['div', 'section', 'article', 'p'], selector)
        for container in containers:
            text = container.get_text(separator='\n', strip=True)
            # Only accept if it has substantial content (more than 50 characters)
            if text and len(text) > 50:
                print(f"[DESCRIPTION] Found description ({len(text)} chars) using selector: {selector}")
                return text

    # Try og:description as fallback
    og_desc = soup.find('meta', property='og:description')
    if og_desc and og_desc.get('content'):
        desc = og_desc['content'].strip()
        if len(desc) > 50:
            print(f"[DESCRIPTION] Found description ({len(desc)} chars) from og:description")
            return desc

    # Try meta description
    meta_desc = soup.find('meta', attrs={'name': 'description'})
    if meta_desc and meta_desc.get('content'):
        desc = meta_desc['content'].strip()
        if len(desc) > 50:
            print(f"[DESCRIPTION] Found description ({len(desc)} chars) from meta description")
            return desc

    print("[DESCRIPTION] No description found")
    return None


def extract_fitment(soup):
    """Extract vehicle fitment information from page."""
    # Look for fitment sections
    selectors = [
        {'class': re.compile(r'fitment', re.I)},
        {'id': re.compile(r'fitment', re.I)},
        {'class': re.compile(r'application', re.I)},
        {'class': re.compile(r'compatibility', re.I)}
    ]

    for selector in selectors:
        container = soup.find(['div', 'section', 'table'], selector)
        if container:
            return str(container)

    return None


def extract_images(soup, base_url):
    """
    Extract product image URLs from page.
    Focuses on finding slideshow/gallery images, not logos or icons.
    """
    images = []

    print("[IMAGE_EXTRACTOR] Starting image extraction...")

    # Common patterns for slideshow/gallery images
    slideshow_patterns = [
        # Data attributes (lazy loading)
        'data-src', 'data-lazy', 'data-image', 'data-zoom-image', 'data-large',
        # Standard attributes
        'src', 'srcset'
    ]

    # Look for gallery/slideshow containers first
    gallery_selectors = [
        {'class': re.compile(r'(slider|slideshow|carousel|gallery|product[_-]?images?)', re.I)},
        {'id': re.compile(r'(slider|slideshow|carousel|gallery|product[_-]?images?)', re.I)},
        {'data-gallery': True},
        {'role': 'gallery'}
    ]

    for selector in gallery_selectors:
        containers = soup.find_all(['div', 'ul', 'section'], selector)
        for container in containers:
            print(f"[IMAGE_EXTRACTOR] Found gallery container: {container.get('class', container.get('id'))}")
            # Find all images in this container
            for img in container.find_all('img'):
                for attr in slideshow_patterns:
                    src = img.get(attr)
                    if src:
                        # Handle srcset (multiple images)
                        if attr == 'srcset':
                            # srcset format: "url1 1x, url2 2x" or "url1 400w, url2 800w"
                            urls = [u.strip().split()[0] for u in src.split(',')]
                            for url in urls:
                                full_url = urljoin(base_url, url)
                                if _is_product_image(full_url) and full_url not in images:
                                    print(f"[IMAGE_EXTRACTOR] Found image (srcset): {full_url}")
                                    images.append(full_url)
                        else:
                            full_url = urljoin(base_url, src)
                            if _is_product_image(full_url) and full_url not in images:
                                print(f"[IMAGE_EXTRACTOR] Found image ({attr}): {full_url}")
                                images.append(full_url)
                        break  # Found an image source, move to next img tag

    # If no images found in gallery, look for og:image and schema.org
    if not images:
        print("[IMAGE_EXTRACTOR] No gallery found, trying meta tags...")

        # Try og:image
        og_image = soup.find('meta', property='og:image')
        if og_image and og_image.get('content'):
            full_url = urljoin(base_url, og_image['content'])
            if _is_product_image(full_url):
                print(f"[IMAGE_EXTRACTOR] Found og:image: {full_url}")
                images.append(full_url)

        # Try schema.org markup
        for img in soup.find_all('img', itemprop='image'):
            src = img.get('src') or img.get('data-src')
            if src:
                full_url = urljoin(base_url, src)
                if _is_product_image(full_url) and full_url not in images:
                    print(f"[IMAGE_EXTRACTOR] Found schema.org image: {full_url}")
                    images.append(full_url)

    # Also look for thumbnail images that might link to full-size
    if len(images) < 3:
        print("[IMAGE_EXTRACTOR] Looking for thumbnail links...")
        for link in soup.find_all('a', href=True):
            href = link.get('href', '')
            # Check if link points to an image file
            if any(ext in href.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                full_url = urljoin(base_url, href)
                if _is_product_image(full_url) and full_url not in images:
                    print(f"[IMAGE_EXTRACTOR] Found linked image: {full_url}")
                    images.append(full_url)

    print(f"[IMAGE_EXTRACTOR] Total images found: {len(images)}")
    return images[:10]  # Return up to 10 images


def extract_images_selenium(driver, base_url):
    """
    Extract product image URLs from a Selenium-rendered page.
    Specifically designed to find slideshow/gallery images that are loaded via JavaScript.

    Args:
        driver: Selenium WebDriver instance
        base_url: Base URL for resolving relative paths

    Returns:
        List of image URLs
    """
    images = []

    print("[IMAGE_EXTRACTOR_SELENIUM] Starting image extraction from rendered page...")

    try:
        # Wait a bit more for any lazy-loaded images
        time.sleep(2)

        # Look for slideshow/gallery containers using Selenium
        gallery_selectors = [
            "div[class*='slider']", "div[class*='slideshow']", "div[class*='carousel']",
            "div[class*='gallery']", "div[class*='product-image']", "div[id*='slider']",
            "div[id*='slideshow']", "div[id*='carousel']", "div[id*='gallery']",
            "ul[class*='slider']", "ul[class*='slideshow']", "ul[class*='carousel']",
            "[data-gallery]", "[role='gallery']", ".product-gallery", ".product-images"
        ]

        for selector in gallery_selectors:
            try:
                containers = driver.find_elements(By.CSS_SELECTOR, selector)
                if containers:
                    print(f"[IMAGE_EXTRACTOR_SELENIUM] Found {len(containers)} container(s) matching: {selector}")

                    for container in containers:
                        # Find all images within this container
                        img_elements = container.find_elements(By.TAG_NAME, "img")
                        print(f"[IMAGE_EXTRACTOR_SELENIUM] Found {len(img_elements)} img elements in container")

                        for img in img_elements:
                            # Try multiple attributes
                            for attr in ['src', 'data-src', 'data-lazy', 'data-image', 'data-zoom-image', 'data-large', 'data-zoom']:
                                try:
                                    src = img.get_attribute(attr)
                                    if src:
                                        # Accept both http and https URLs, and relative paths
                                        if src.startswith('http') or src.startswith('//'):
                                            # Normalize // to https://
                                            if src.startswith('//'):
                                                src = 'https:' + src

                                            # Check if it's an image file (don't filter by pattern, get ALL images)
                                            if any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif']):
                                                if src not in images:
                                                    print(f"[IMAGE_EXTRACTOR_SELENIUM] Found image ({attr}): {src}")
                                                    images.append(src)
                                                    break
                                except:
                                    pass

                            # Also check srcset
                            try:
                                srcset = img.get_attribute('srcset')
                                if srcset:
                                    # Parse srcset
                                    urls = [u.strip().split()[0] for u in srcset.split(',')]
                                    for url in urls:
                                        if url.startswith('http') or url.startswith('//'):
                                            if url.startswith('//'):
                                                url = 'https:' + url
                                            if any(ext in url.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif']):
                                                if url not in images:
                                                    print(f"[IMAGE_EXTRACTOR_SELENIUM] Found image (srcset): {url}")
                                                    images.append(url)
                            except:
                                pass

            except Exception as e:
                continue  # Try next selector

        # If we found images, return them ALL (no limit)
        if images:
            print(f"[IMAGE_EXTRACTOR_SELENIUM] Total images found in galleries: {len(images)}")
            return images  # Return ALL images

        # Fallback: Find all product images on page
        print("[IMAGE_EXTRACTOR_SELENIUM] No gallery found, searching all images...")
        all_images = driver.find_elements(By.TAG_NAME, "img")
        print(f"[IMAGE_EXTRACTOR_SELENIUM] Found {len(all_images)} total img elements")

        for img in all_images:
            try:
                src = img.get_attribute('src')
                if src and (src.startswith('http') or src.startswith('//')):
                    if src.startswith('//'):
                        src = 'https:' + src
                    if any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif']):
                        if src not in images:
                            # Check if image is visible (likely product image)
                            try:
                                if img.is_displayed():
                                    print(f"[IMAGE_EXTRACTOR_SELENIUM] Found visible image: {src}")
                                    images.append(src)
                            except:
                                # If we can't check visibility, include it anyway
                                images.append(src)
            except:
                pass

    except Exception as e:
        print(f"[IMAGE_EXTRACTOR_SELENIUM ERROR] {str(e)}")

    print(f"[IMAGE_EXTRACTOR_SELENIUM] Total images found: {len(images)}")
    return images  # Return ALL images, no limit


def _is_product_image(url):
    """
    Filter out logos, icons, and other non-product images.
    """
    url_lower = url.lower()

    # Skip common non-product images
    skip_patterns = [
        'logo', 'icon', 'sprite', 'badge', 'banner', 'header', 'footer',
        'placeholder', 'loading', 'blank', 'spacer', '1x1', 'avatar',
        'social', 'payment', 'badge', 'award', 'certif'
    ]

    for pattern in skip_patterns:
        if pattern in url_lower:
            return False

    # Must be an actual image file
    if not any(ext in url_lower for ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif']):
        return False

    return True


def extract_price(soup):
    """Extract product price from page."""
    # Try schema.org JSON-LD
    for script in soup.find_all('script', type='application/ld+json'):
        try:
            data = json.loads(script.string)
            if isinstance(data, dict) and data.get('@type') == 'Product':
                offers = data.get('offers', {})
                if isinstance(offers, dict):
                    price = offers.get('price')
                    if price:
                        return float(price)
        except:
            pass

    # Try common price classes
    price_selectors = [
        {'class': re.compile(r'price', re.I)},
        {'itemprop': 'price'}
    ]

    for selector in price_selectors:
        price_elem = soup.find(['span', 'div', 'p'], selector)
        if price_elem:
            price_text = price_elem.get_text(strip=True)
            # Extract numeric value
            match = re.search(r'[\d,]+\.?\d*', price_text.replace(',', ''))
            if match:
                try:
                    return float(match.group())
                except:
                    pass

    return None


def extract_availability(soup):
    """Extract availability status from page."""
    # Look for availability indicators
    text = soup.get_text().lower()

    if any(phrase in text for phrase in ['in stock', 'available', 'ready to ship']):
        return "IN_STOCK"
    elif any(phrase in text for phrase in ['out of stock', 'sold out', 'unavailable']):
        return "OUT_OF_STOCK"
    elif any(phrase in text for phrase in ['backorder', 'back order', 'pre-order']):
        return "BACKORDER"
    elif any(phrase in text for phrase in ['special order', 'made to order', 'ships from manufacturer']):
        return "SPECIAL_ORDER"
    elif any(phrase in text for phrase in ['discontinued', 'no longer available']):
        return "DISCONTINUED"

    return "UNKNOWN"
