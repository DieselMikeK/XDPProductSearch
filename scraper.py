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

# Try to import undetected-chromedriver for advanced bot detection bypass
try:
    import undetected_chromedriver as uc
    UNDETECTED_CHROME_AVAILABLE = True
    print("[SCRAPER] undetected-chromedriver loaded - advanced bot detection bypass enabled")
except ImportError:
    UNDETECTED_CHROME_AVAILABLE = False
    print("[SCRAPER] undetected-chromedriver not available - using standard Selenium")


# Configure requests with a user agent to avoid blocks
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# Timeout for requests
TIMEOUT = 15


def create_selenium_driver(headless=True, stealth_mode=False):
    """
    Create a Chrome WebDriver for Selenium scraping.

    Args:
        headless: Run in headless mode (default True)
        stealth_mode: Use anti-detection measures for sites with bot protection (default False)

    Returns:
        WebDriver instance
    """
    if not SELENIUM_AVAILABLE:
        raise RuntimeError("Selenium is not available")

    # Configure Chrome options
    chrome_options = Options()

    if headless:
        chrome_options.add_argument("--headless")  # Run in background

    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument(f"user-agent={HEADERS['User-Agent']}")

    if stealth_mode:
        # Anti-detection measures for sites with strong bot protection
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)

        # Add realistic browser preferences
        prefs = {
            "profile.default_content_setting_values.notifications": 2,
            "credentials_enable_service": False,
            "profile.password_manager_enabled": False
        }
        chrome_options.add_experimental_option("prefs", prefs)

    # Create service with ChromeDriverManager
    service = Service(ChromeDriverManager().install())

    # Create driver
    driver = webdriver.Chrome(service=service, options=chrome_options)
    driver.set_page_load_timeout(30)

    if stealth_mode:
        # Remove navigator.webdriver flag
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
            """
        })

    return driver


def create_undetected_driver(headless=False):
    """
    Create an undetected Chrome WebDriver for bypassing advanced bot detection.
    Uses undetected-chromedriver which is specifically designed to avoid detection.

    Args:
        headless: Run in headless mode (default False, not recommended for bot detection)

    Returns:
        Undetected WebDriver instance
    """
    if not UNDETECTED_CHROME_AVAILABLE:
        raise RuntimeError("undetected-chromedriver is not available")

    options = uc.ChromeOptions()
    options.add_argument("--window-size=1920,1080")

    if headless:
        options.add_argument("--headless=new")

    # Create undetected driver with automatic version detection
    # use_subprocess=True helps with stability on some systems
    driver = uc.Chrome(options=options, use_subprocess=True)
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


def _scrape_xtremediesel_via_api(sku, base_url):
    """
    XtremeDiesel renders results via a Searchspring JSON API (shadow DOM never paints).
    Hit the API directly to get the product URL, then optionally fetch the product page.
    """
    site_id = "k72wrs"  # Discovered from search page preconnect: k72wrs.a.searchspring.io
    api_url = f"https://{site_id}.a.searchspring.io/api/search/search.json"
    params = {
        "q": sku,
        "siteId": site_id,
        "resultsFormat": "native",
        "resultsPerPage": 10
    }

    try:
        print(f"[XTREME] Fetching Searchspring API: {api_url} params={params}")
        resp = requests.get(
            api_url,
            params=params,
            headers={**HEADERS, "Accept": "application/json"},
            timeout=TIMEOUT
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"[XTREME] Search API request failed: {e}")
        return None

    results = data.get("results") or data.get("result") or []
    if not results:
        print("[XTREME] No results returned from Searchspring API")
        return None

    sku_upper = sku.upper()

    def candidate_values(item):
        """Collect possible SKU-like fields from a result item."""
        candidates = []
        keys = [
            "sku", "code", "mfg_sku", "mfg_part_number",
            "partnumber", "partNumber", "mpn", "id"
        ]

        for key in keys:
            val = item.get(key)
            if val:
                candidates.append(str(val))

        attrs = item.get("attributes") or {}
        for key in keys:
            val = attrs.get(key) or attrs.get(key.upper()) or attrs.get(key.lower())
            if val:
                candidates.append(str(val))

        mappings = item.get("mappings") or {}
        if isinstance(mappings, dict):
            core = mappings.get("core") or {}
            if isinstance(core, dict):
                for key in keys:
                    val = core.get(key)
                    if val:
                        candidates.append(str(val))

        return candidates

    best = None
    for item in results:
        vals = candidate_values(item)
        if any(sku_upper in v.upper() for v in vals):
            best = item
            break

    if best is None:
        best = results[0]
        print("[XTREME] Exact SKU match not found, using first result from API")

    product_url = best.get("url") or best.get("link") or best.get("productUrl")
    if product_url:
        product_url = urljoin(base_url, product_url)

    title = best.get("name") or best.get("title")
    raw_price = (
        best.get("price")
        or best.get("salePrice")
        or best.get("msrp")
        or best.get("priceSale")
    )

    availability = None
    available_field = best.get("availability") or best.get("available") or best.get("inStock")
    if isinstance(available_field, bool):
        availability = "IN_STOCK" if available_field else "OUT_OF_STOCK"
    elif isinstance(available_field, str):
        if available_field.lower() in ["in_stock", "instock", "available", "true", "yes"]:
            availability = "IN_STOCK"
        elif available_field.lower() in ["out_of_stock", "unavailable", "false", "no"]:
            availability = "OUT_OF_STOCK"

    # Optionally enrich with product page HTML
    if product_url:
        try:
            product_resp = requests.get(
                product_url,
                headers={**HEADERS, "Accept": "text/html,application/xhtml+xml"},
                timeout=TIMEOUT
            )
            product_resp.raise_for_status()
            product_soup = BeautifulSoup(product_resp.text, "html.parser")

            title_from_page = extract_title(product_soup)
            if title_from_page:
                title = title_from_page

            price_from_page = extract_price(product_soup)
            if price_from_page:
                raw_price = raw_price or price_from_page

            availability_from_page = extract_availability(product_soup)
            if availability_from_page:
                availability = availability_from_page
        except Exception as e:
            print(f"[XTREME] Failed to enrich from product page: {e}")

    # If we found a URL, default to IN_STOCK to signal presence even if availability was unclear
    if product_url and not availability:
        availability = "IN_STOCK"

    result = {
        "product_url": product_url,
        "title": title,
        "price": raw_price,
        "availability": availability,
    }

    print(f"[XTREME] API result -> URL: {product_url}, title: {title}, price: {raw_price}, availability: {availability}")
    return result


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
    Uses Selenium with stealth mode for sites with strong bot protection (e.g., XtremeDiesel).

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
        "fitment_html": None,
        "error": None
    }

    # Check if this vendor needs Selenium (XtremeDiesel has strong bot protection)
    use_selenium = vendor["name"].lower() == "xtremediesel"

    if use_selenium and not SELENIUM_AVAILABLE:
        result["error"] = "Selenium required but not available"
        print(f"[COMPETITOR ERROR] {result['error']}")
        return result

    # For XtremeDiesel, try Searchspring JSON API first (bypasses shadow DOM entirely)
    if use_selenium:
        api_result = _scrape_xtremediesel_via_api(sku, vendor["base_url"])
        if api_result and api_result.get("product_url"):
            print("[COMPETITOR] XtremeDiesel resolved via Searchspring API (no DOM scraping needed)")
            result.update(api_result)
            return result

    driver = None

    try:
        if use_selenium:
            # Use undetected-chromedriver for XtremeDiesel to bypass bot detection
            print(f"[COMPETITOR] Using undetected Chrome for {vendor['name']}")
            if UNDETECTED_CHROME_AVAILABLE:
                try:
                    driver = create_undetected_driver(headless=False)
                    print(f"[COMPETITOR] Successfully created undetected Chrome driver")
                except Exception as e:
                    print(f"[COMPETITOR] Failed to create undetected driver: {e}")
                    print(f"[COMPETITOR] Falling back to standard Selenium with stealth mode")
                    driver = create_selenium_driver(headless=False, stealth_mode=True)
            else:
                print(f"[COMPETITOR] undetected-chromedriver not available, using standard Selenium")
                driver = create_selenium_driver(headless=False, stealth_mode=True)

            # Step 1: Navigate to search page with human-like behavior
            print(f"[COMPETITOR] Navigating to: {result['search_url']}")
            driver.get(result["search_url"])

            # Wait for page to load and check what we have
            time.sleep(3)

            # Step 2: Find product link
            # XtremeDiesel uses custom elements that load via JavaScript
            product_url = None

            print(f"[COMPETITOR] Looking for x-product-card elements...")
            try:
                # First check what elements exist on the page
                initial_check = """
                return {
                    hasXSearch: !!document.querySelector('x-search'),
                    hasSearchWrapper: !!document.querySelector('#js-search-results-wrapper'),
                    productCards: document.querySelectorAll('x-product-card').length,
                    bodyHTML: document.body.innerHTML.substring(0, 500)
                };
                """
                initial_state = driver.execute_script(initial_check)
                print(f"[COMPETITOR] Initial state - x-search exists: {initial_state.get('hasXSearch')}")
                print(f"[COMPETITOR] Initial state - search wrapper exists: {initial_state.get('hasSearchWrapper')}")
                print(f"[COMPETITOR] Initial state - product cards: {initial_state.get('productCards')}")

                # Wait a bit for the page to fully load (no scrolling needed)
                print(f"[COMPETITOR] Waiting for page to fully load...")
                time.sleep(2)

                # Check for x-product-card elements directly in the DOM
                card_check_script = """
                const productCards = document.querySelectorAll('x-product-card');
                return productCards.length;
                """
                card_count = driver.execute_script(card_check_script)
                print(f"[COMPETITOR] Found {card_count} x-product-card elements in DOM")

                # Use JavaScript to directly access x-product-card elements and their attributes
                # This works with Shadow DOM because we're querying the actual elements, not parsing HTML
                if card_count > 0:
                    print(f"[COMPETITOR] Accessing x-product-card elements via JavaScript...")
                    # Get all product cards and find the one with matching SKU
                    js_script = f"""
                    const productCards = document.querySelectorAll('x-product-card');
                    const results = [];

                    for (let card of productCards) {{
                        const cardSku = card.getAttribute('sku');
                        const cardLink = card.getAttribute('link');
                        const cardName = card.getAttribute('name');

                        results.push({{
                            sku: cardSku,
                            link: cardLink,
                            name: cardName
                        }});

                        if (cardSku === '{sku}') {{
                            return {{found: true, link: cardLink, name: cardName}};
                        }}
                    }}

                    return {{found: false, cards: results}};
                    """

                    result_data = driver.execute_script(js_script)

                    if result_data.get('found'):
                        product_url = result_data.get('link')
                        print(f"[COMPETITOR] Found matching product: {result_data.get('name')}")
                        print(f"[COMPETITOR] Product URL: {product_url}")
                    else:
                        # SKU not found, but log what we did find
                        cards = result_data.get('cards', [])
                        print(f"[COMPETITOR] SKU {sku} not found in {len(cards)} cards")
                        if cards:
                            print(f"[COMPETITOR] Available cards:")
                            for idx, card in enumerate(cards[:5]):
                                print(f"[COMPETITOR]   Card {idx+1}: SKU={card.get('sku')}, Name={card.get('name', '')[:50]}")
                else:
                    print(f"[COMPETITOR] No x-product-card elements found via querySelectorAll")
                    print(f"[COMPETITOR] This might be a Shadow DOM issue or the page hasn't loaded properly")

                # DEBUG: Keep browser open for inspection only if we didn't find the product
                if not product_url:
                    screenshot_path = "xtremediesel_debug.png"
                    driver.save_screenshot(screenshot_path)
                    print(f"[COMPETITOR] Screenshot saved to: {screenshot_path}")

                    print(f"\n[COMPETITOR] ============================================")
                    print(f"[COMPETITOR] BROWSER WINDOW IS OPEN FOR INSPECTION")
                    print(f"[COMPETITOR] Please inspect the page to verify HTML structure")
                    print(f"[COMPETITOR] Press ENTER in this terminal when done...")
                    print(f"[COMPETITOR] ============================================\n")
                    input("Press ENTER to continue...")

                # If we found the URL from DOM, skip the fallback search
                if not product_url:
                    # Now try to find the product with matching SKU
                    js_script = f"""
                // Look for x-product-card elements directly in the DOM
                const productCards = document.querySelectorAll('x-product-card');
                console.log('Found', productCards.length, 'product cards in DOM');

                for (let card of productCards) {{
                    const cardSku = card.getAttribute('sku');
                    const cardLink = card.getAttribute('link');
                    const cardName = card.getAttribute('name');
                    console.log('Card SKU:', cardSku, 'Link:', cardLink);

                    if (cardSku === '{sku}' && cardLink) {{
                        console.log('Match found! Returning link:', cardLink);
                        return cardLink;
                    }}
                }}

                console.log('No matching SKU found');
                return null;
                """

                    product_url = driver.execute_script(js_script)

                    if product_url:
                        print(f"[COMPETITOR] Found product link in DOM: {product_url}")

                if not product_url:
                    print(f"[COMPETITOR] No product found in Shadow DOM, trying standard HTML...")
                    # Fallback: parse regular HTML
                    page_source = driver.page_source
                    search_soup = BeautifulSoup(page_source, 'html.parser')
                    product_url = find_product_link(
                        search_soup,
                        vendor["base_url"],
                        sku,
                        vendor.get("product_page_hint", "")
                    )

            except Exception as e:
                print(f"[COMPETITOR] Shadow DOM access failed: {e}")
                print(f"[COMPETITOR] Trying standard HTML parsing...")
                page_source = driver.page_source
                search_soup = BeautifulSoup(page_source, 'html.parser')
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

            # Step 3: Navigate to product page with human-like behavior
            time.sleep(2)  # Pause like a human would
            driver.get(product_url)
            time.sleep(3)

            # Scroll on product page
            driver.execute_script("window.scrollTo(0, 400);")
            time.sleep(1)

            # Get product page source
            product_source = driver.page_source
            product_soup = BeautifulSoup(product_source, 'html.parser')

            # Extract data
            result["title"] = extract_title(product_soup)
            result["availability"] = extract_availability(product_soup)
            result["price"] = extract_price(product_soup)
            result["fitment_html"] = extract_fitment(product_soup)
            result["fitment_html"] = extract_fitment(product_soup)

            print(f"[COMPETITOR] {vendor['name']} - Title: {result['title']}, Availability: {result['availability']}")

        else:
            # Use requests for other competitors
            time.sleep(1)

            # Use a session to maintain cookies like a real browser
            session = requests.Session()

            # Very realistic Chrome 131 headers to avoid bot detection
            enhanced_headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br, zstd',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1',
                'sec-ch-ua': '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
                'Cache-Control': 'max-age=0'
            }

            print(f"[COMPETITOR] Searching {vendor['name']}: {result['search_url']}")

            # Step 1: Search for product
            search_response = session.get(result["search_url"], headers=enhanced_headers, timeout=TIMEOUT)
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

            # Step 3: Scrape product page (use same session to maintain cookies)
            time.sleep(1)  # Small delay before fetching product page

            # Update headers for navigation from search to product page
            enhanced_headers['Sec-Fetch-Site'] = 'same-origin'
            enhanced_headers['Referer'] = result["search_url"]

            product_response = session.get(product_url, headers=enhanced_headers, timeout=TIMEOUT)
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
    all_links = soup.find_all('a', href=True)
    print(f"[LINK_FINDER] Found {len(all_links)} total links on page")

    # Look for links containing the SKU or in product sections
    for link in all_links:
        href = link['href']
        full_url = urljoin(base_url, href)
        href_lower = href.lower()
        sku_lower = sku.lower()

        # Skip non-product links (common patterns to avoid)
        skip_patterns = ['javascript:', 'mailto:', '#', '/cart', '/checkout', '/account',
                        '/login', '/search', '/category', '/categories', '?page=', '?sort=']
        if any(pattern in href_lower for pattern in skip_patterns):
            continue

        # Get link context
        link_text = link.get_text(strip=True)
        parent_text = link.parent.get_text(strip=True) if link.parent else ""

        # Check all HTML attributes for SKU (data-sku, data-product-id, etc.)
        link_attrs_str = ' '.join([f"{k}={v}" for k, v in link.attrs.items() if isinstance(v, str)])

        # Priority 1: Link text or nearby text contains the SKU
        if sku_lower in link_text.lower() or sku_lower in parent_text.lower():
            # If we have a hint, prefer links with the hint
            if hint and hint.lower() in href_lower:
                print(f"[LINK_FINDER] High priority match (SKU in text + hint in URL): {full_url}")
                candidates.append(('high', full_url, link_text))
                continue
            else:
                # No hint or hint not in URL, but SKU is in text - still a good match
                print(f"[LINK_FINDER] Medium-high priority match (SKU in text): {full_url}")
                candidates.append(('medium-high', full_url, link_text))
                continue

        # Priority 2: SKU appears in HTML attributes (data-sku, etc.)
        if sku_lower in link_attrs_str.lower():
            print(f"[LINK_FINDER] Medium priority match (SKU in attributes): {full_url}")
            candidates.append(('medium', full_url, link_text))
            continue

        # Priority 3: SKU appears in the URL itself
        if sku_lower in href_lower:
            if hint and hint.lower() in href_lower:
                print(f"[LINK_FINDER] Medium priority match (SKU in URL + hint): {full_url}")
                candidates.append(('medium', full_url, link_text))
            else:
                print(f"[LINK_FINDER] Medium-low priority match (SKU in URL): {full_url}")
                candidates.append(('medium-low', full_url, link_text))
            continue

        # Priority 4: URL matches the hint pattern and looks like a product detail page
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
        # Sort by priority (high > medium-high > medium > medium-low > low)
        priority_order = {'high': 0, 'medium-high': 1, 'medium': 2, 'medium-low': 3, 'low': 4}
        candidates.sort(key=lambda x: priority_order.get(x[0], 99))
        best = candidates[0]
        print(f"[LINK_FINDER] Selected: {best[1]} (priority: {best[0]}, text: '{best[2][:50]}')")
        return best[1]

    # If no candidates found, print debug info about what links we saw
    print(f"[LINK_FINDER] No product link found. Showing first 10 non-skipped links for debugging:")
    debug_count = 0
    for link in all_links[:30]:  # Check first 30 links
        href = link['href']
        href_lower = href.lower()
        skip_patterns = ['javascript:', 'mailto:', '#', '/cart', '/checkout', '/account',
                        '/login', '/search', '/category', '/categories', '?page=', '?sort=']
        if any(pattern in href_lower for pattern in skip_patterns):
            continue

        link_text = link.get_text(strip=True)[:50]
        print(f"[LINK_FINDER DEBUG] Link {debug_count + 1}: {urljoin(base_url, href)} | Text: '{link_text}'")
        debug_count += 1
        if debug_count >= 10:
            break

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
