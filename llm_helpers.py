"""
LLM/GPT helper functions for analyzing product data.

THIS MODULE IS A PLACEHOLDER for future integration with OpenAI/Claude/other LLM APIs.
Current implementation uses simple Python logic to demonstrate the data flow.

TO INTEGRATE A REAL LLM:
1. Add your API key configuration
2. Replace the analyze_product_data() function body with actual API calls
3. Pass the combined product data as context to the LLM
4. Parse the LLM response into the required return format
"""

import re
from datetime import datetime


# Fixed list of allowed tags
ALLOWED_TAGS = [
    "1999-2010: Dodge",
    "2011-2026+: Dodge",
    "1999-2010: Ford",
    "2011-2026+: Ford",
    "1999-2010: GM",
    "2011-2026+: GM",
    "1999-2010: Jeep",
    "2011-2026+: Jeep",
]


def analyze_product_data(combined_data):
    """
    Analyze scraped product data and generate store-ready content.

    THIS IS A PLACEHOLDER FUNCTION. Replace this with actual LLM API calls.

    Args:
        combined_data: Dictionary containing:
            - title: Product title
            - sku: Product SKU
            - manufacturer: Manufacturer name
            - pricing: Price sheet data (cost, MAP, MSRP, UPC, etc.)
            - scraped: Web scraped data (manufacturer_data, competitor_data)

    Returns:
        Dictionary with:
            - manufacturer: Manufacturer name
            - sku: Product SKU
            - clean_title: Cleaned product title
            - store_description: Generated description for store
            - feature_bullets: List of feature bullet points
            - fitment_structured: Structured fitment data
            - main_image_urls: Selected main product images
            - competitor_statuses: Dict of {site_name: {status, reason}}
            - overall_status: ACTIVE / DISCONTINUED / UNKNOWN
            - overall_reason: Explanation of status
            - selected_tags: List of tags from ALLOWED_TAGS
    """

    # ============================================================================
    # PLACEHOLDER LOGIC - REPLACE THIS ENTIRE SECTION WITH LLM API CALL
    # ============================================================================

    # Example of how you might call an LLM:
    #
    # prompt = f"""
    # Analyze this product data and generate store content:
    #
    # Product: {combined_data['title']}
    # SKU: {combined_data['sku']}
    # Manufacturer: {combined_data['manufacturer']}
    #
    # Pricing: {combined_data['pricing']}
    #
    # Manufacturer Data: {combined_data['scraped']['manufacturer_data']}
    #
    # Competitor Data: {combined_data['scraped']['competitor_data']}
    #
    # Generate:
    # 1. A clean, professional product description
    # 2. Key feature bullets
    # 3. Determine if product is ACTIVE, DISCONTINUED, or UNKNOWN
    # 4. Select appropriate tags from: {ALLOWED_TAGS}
    # """
    #
    # response = openai.ChatCompletion.create(
    #     model="gpt-4",
    #     messages=[{"role": "user", "content": prompt}]
    # )
    #
    # Parse response and extract structured data...

    # ============================================================================

    # For now, use simple placeholder logic:

    manufacturer = combined_data["manufacturer"]
    sku = combined_data["sku"]
    title = combined_data["title"]
    pricing = combined_data.get("pricing", {})
    scraped = combined_data.get("scraped", {})
    manufacturer_data = scraped.get("manufacturer_data", {})
    competitor_data = scraped.get("competitor_data", [])

    # Clean title (remove extra manufacturer mentions, clean up formatting)
    clean_title = title.strip()

    # Generate simple description
    description_parts = [
        f"Product: {clean_title}",
        f"SKU: {sku}",
        f"Manufacturer: {manufacturer}",
        ""
    ]

    if manufacturer_data.get("description"):
        description_parts.append("Description:")
        description_parts.append(manufacturer_data["description"][:500])  # Truncate
        description_parts.append("")

    if pricing.get("cost"):
        description_parts.append(f"Dealer Cost: ${pricing['cost']}")
    if pricing.get("map"):
        description_parts.append(f"MAP Price: ${pricing['map']}")
    if pricing.get("msrp"):
        description_parts.append(f"MSRP: ${pricing['msrp']}")
    if pricing.get("upc"):
        description_parts.append(f"UPC: {pricing['upc']}")

    store_description = "\n".join(description_parts)

    # Feature bullets (placeholder)
    feature_bullets = [
        f"Manufacturer: {manufacturer}",
        f"Part Number: {sku}",
        "High-quality construction",
        "Direct fit application"
    ]

    # Fitment (extract year ranges and makes from fitment HTML)
    fitment_structured = extract_fitment_info(manufacturer_data.get("fitment_html", ""))

    # Select main images - PRIORITIZE PRICE SHEET IMAGES
    main_image_urls = []

    # First, get images from price sheet (most reliable source)
    price_sheet_images = pricing.get("image_url", "") or pricing.get("images", "")
    if price_sheet_images:
        # Handle pipe-separated URLs from price sheet
        if isinstance(price_sheet_images, str):
            # Split by pipe character
            image_list = [img.strip() for img in price_sheet_images.split('|') if img.strip()]
            main_image_urls.extend(image_list)
            print(f"[LLM_HELPER] Found {len(image_list)} images from price sheet")

    # Then add scraped images if we don't have enough
    scraped_images = manufacturer_data.get("image_urls", [])
    for img_url in scraped_images:
        if img_url not in main_image_urls:
            main_image_urls.append(img_url)

    print(f"[LLM_HELPER] Total image URLs selected: {len(main_image_urls)}")

    # Analyze competitor statuses
    competitor_statuses = {}

    # Add manufacturer status
    if manufacturer_data.get("error"):
        competitor_statuses[manufacturer] = {
            "status": "UNKNOWN",
            "reason": manufacturer_data["error"]
        }
    elif manufacturer_data.get("product_url"):
        competitor_statuses[manufacturer] = {
            "status": "ACTIVE",
            "reason": f"Product found on manufacturer site: {manufacturer_data['product_url']}"
        }
    else:
        competitor_statuses[manufacturer] = {
            "status": "UNKNOWN",
            "reason": "Could not verify on manufacturer site"
        }

    # Add competitor statuses
    for comp in competitor_data:
        name = comp["vendor_name"]
        if comp.get("error"):
            competitor_statuses[name] = {
                "status": "UNKNOWN",
                "reason": comp["error"]
            }
        elif comp.get("availability"):
            competitor_statuses[name] = {
                "status": comp["availability"],
                "reason": f"Found on {name}"
            }
        else:
            competitor_statuses[name] = {
                "status": "UNKNOWN",
                "reason": "Could not determine availability"
            }

    # Determine overall status
    all_statuses = [info["status"] for info in competitor_statuses.values()]

    if any(s == "DISCONTINUED" for s in all_statuses):
        overall_status = "DISCONTINUED"
        overall_reason = "Product appears to be discontinued on one or more sites"
    elif any(s in ["ACTIVE", "IN_STOCK"] for s in all_statuses):
        overall_status = "ACTIVE"
        overall_reason = "Product is available from manufacturer or competitors"
    else:
        overall_status = "UNKNOWN"
        overall_reason = "Could not verify product availability"

    # Select tags based on fitment
    selected_tags = select_tags_from_fitment(fitment_structured)

    return {
        "manufacturer": manufacturer,
        "sku": sku,
        "clean_title": clean_title,
        "store_description": store_description,
        "feature_bullets": feature_bullets,
        "fitment_structured": fitment_structured,
        "main_image_urls": main_image_urls,
        "competitor_statuses": competitor_statuses,
        "overall_status": overall_status,
        "overall_reason": overall_reason,
        "selected_tags": selected_tags
    }


def extract_fitment_info(fitment_html):
    """
    Extract structured fitment information from HTML.

    THIS IS A PLACEHOLDER. In production, use LLM to parse fitment properly.

    Args:
        fitment_html: Raw HTML containing fitment data

    Returns:
        List of fitment entries: [{"year": "2015-2020", "make": "Ford", "model": "F-150"}]
    """
    if not fitment_html:
        return []

    # Simple regex extraction (replace with LLM parsing)
    fitment_entries = []

    # Look for year patterns like "2015-2020" or "2015"
    year_pattern = r'\b(\d{4})(?:-(\d{4}))?\b'
    years = re.findall(year_pattern, fitment_html)

    # Look for common makes
    makes = ["Ford", "Dodge", "GM", "Chevrolet", "GMC", "Jeep", "Ram"]
    found_makes = [make for make in makes if make.lower() in fitment_html.lower()]

    if years and found_makes:
        for year in years[:3]:  # Limit to first 3
            year_str = f"{year[0]}-{year[1]}" if year[1] else year[0]
            for make in found_makes[:2]:  # Limit to first 2
                fitment_entries.append({
                    "year": year_str,
                    "make": make,
                    "model": "Various"
                })

    return fitment_entries


def select_tags_from_fitment(fitment_structured):
    """
    Select appropriate tags based on fitment data.

    Args:
        fitment_structured: List of fitment entries

    Returns:
        List of selected tags from ALLOWED_TAGS
    """
    selected = []

    for entry in fitment_structured:
        year_str = entry.get("year", "")
        make = entry.get("make", "")

        # Extract year range
        if "-" in year_str:
            start_year, end_year = year_str.split("-")
            try:
                start_year = int(start_year)
            except:
                continue
        else:
            try:
                start_year = int(year_str)
            except:
                continue

        # Normalize make
        make_normalized = make
        if "chev" in make.lower() or "gmc" in make.lower():
            make_normalized = "GM"

        # Select tag
        if start_year >= 2011:
            tag = f"2011-2026+: {make_normalized}"
        else:
            tag = f"1999-2010: {make_normalized}"

        if tag in ALLOWED_TAGS and tag not in selected:
            selected.append(tag)

    return selected if selected else ["2011-2026+: Ford"]  # Default fallback
