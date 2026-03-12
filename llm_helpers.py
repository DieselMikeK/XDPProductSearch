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

import os
import re
from datetime import datetime

import pandas as pd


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


def load_hydrated_tags(hydrated_tags_path):
    """
    Load hydrated tags from Excel (config/hydratedTags.xlsx).

    Returns:
        Dict keyed by lower-case column name -> list of tag strings.
        If file missing or unreadable, returns {}.
    """
    if not hydrated_tags_path or not os.path.exists(hydrated_tags_path):
        return {}

    try:
        df = pd.read_excel(hydrated_tags_path)
    except Exception as e:
        print(f"[TAGS] Failed to read hydrated tags: {e}")
        return {}

    tags_by_col = {}
    for col in df.columns:
        col_key = str(col).strip().lower().replace(" ", "")
        values = []
        for val in df[col].dropna().astype(str):
            stripped = val.strip()
            if stripped:
                values.append(stripped)
        tags_by_col[col_key] = values

    return tags_by_col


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
    hydrated_tags_path = combined_data.get("hydrated_tags_path")

    # Clean title (remove extra manufacturer mentions, clean up formatting)
    clean_title = title.strip()

    # Store description: prefer full manufacturer description with no truncation or extras
    store_description = manufacturer_data.get("description") or ""
    if not store_description.strip():
        store_description = clean_title  # minimal fallback if description missing

    # Feature bullets (placeholder)
    feature_bullets = [
        f"Manufacturer: {manufacturer}",
        f"Part Number: {sku}",
        "High-quality construction",
        "Direct fit application"
    ]

    # Fitment source: prefer manufacturer fitment; fallback to competitors if manufacturer missing
    mfg_fit = str(manufacturer_data.get("fitment_html") or "").strip()
    if mfg_fit:
        fitment_source = " ".join([
            mfg_fit,
            str(manufacturer_data.get("description", "") or ""),
            str(manufacturer_data.get("title", "") or ""),
            str(title or ""),
        ])
    else:
        comp_bits = []
        for comp in competitor_data:
            comp_bits.append(str(comp.get("fitment_html", "") or ""))
            comp_bits.append(str(comp.get("description", "") or ""))
            comp_bits.append(str(comp.get("title", "") or ""))
        comp_bits.append(str(title or ""))
        fitment_source = " ".join([b for b in comp_bits if b.strip()])

    fitment_structured = extract_fitment_info(fitment_source)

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

    # Price sheet details to show under manufacturer in Source Checks
    price_sheet_info = {}
    for key in ["map", "msrp", "upc", "cost"]:
        if pricing.get(key) not in (None, ""):
            price_sheet_info[key] = pricing.get(key)
    if pricing.get("price_sheet_path"):
        price_sheet_info["path"] = pricing.get("price_sheet_path")

    # Add manufacturer status
    mfg_product_url = manufacturer_data.get("product_url")
    mfg_price = manufacturer_data.get("manufacturer_price")
    if manufacturer_data.get("error"):
        competitor_statuses[manufacturer] = {
            "status": "UNKNOWN",
            "reason": manufacturer_data["error"],
            "product_url": mfg_product_url,
            "price": mfg_price,
            "price_sheet": price_sheet_info
        }
    elif manufacturer_data.get("product_url"):
        competitor_statuses[manufacturer] = {
            "status": "ACTIVE",
            "reason": "Product found on manufacturer site",
            "product_url": mfg_product_url,
            "price": mfg_price,
            "price_sheet": price_sheet_info
        }
    else:
        competitor_statuses[manufacturer] = {
            "status": "UNKNOWN",
            "reason": "Could not verify on manufacturer site",
            "product_url": mfg_product_url,
            "price": mfg_price,
            "price_sheet": price_sheet_info
        }

    # Add competitor statuses
    for comp in competitor_data:
        name = comp["vendor_name"]
        comp_url = comp.get("product_url")
        comp_price = comp.get("price")
        if comp.get("error"):
            competitor_statuses[name] = {
                "status": "UNKNOWN",
                "reason": comp["error"],
                "product_url": comp_url,
                "price": comp_price
            }
        elif comp.get("availability"):
            competitor_statuses[name] = {
                "status": comp["availability"],
                "reason": f"Found on {name}",
                "product_url": comp_url,
                "price": comp_price
            }
        else:
            competitor_statuses[name] = {
                "status": "UNKNOWN",
                "reason": "Could not determine availability",
                "product_url": comp_url,
                "price": comp_price
            }

    # Determine overall status
    all_statuses = [info["status"] for info in competitor_statuses.values()]

    if any(s == "DISCONTINUED" for s in all_statuses):
        overall_status = "DISCONTINUED"
        overall_reason = ""
    elif any(s in ["ACTIVE", "IN_STOCK"] for s in all_statuses):
        overall_status = "ACTIVE"
        overall_reason = ""
    else:
        overall_status = "UNKNOWN"
        overall_reason = ""

    # Hydrated tags + engine hint
    hydrated_tags = load_hydrated_tags(hydrated_tags_path)
    engine_hint_text = build_engine_hint_text(combined_data, manufacturer_data, competitor_data)

    # Select tags based on fitment and hydrated tags file
    selected_tags = select_tags_from_fitment(fitment_structured, hydrated_tags, engine_hint_text)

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
    Extract structured fitment information from text/HTML.

    Args:
        fitment_html: Raw HTML/text containing fitment data

    Returns:
        List of fitment entries: [{"year": "2015-2020", "make": "Ford", "model": "F-150"}]
    """
    if not fitment_html:
        return []

    text = re.sub(r"<[^>]+>", " ", str(fitment_html))
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []

    # Known makes (extendable)
    makes = [
        "Ford", "Dodge", "Ram", "Chevrolet", "Chevy", "GMC", "GM",
        "Jeep", "Toyota", "Nissan", "Honda", "Subaru", "Volkswagen", "VW",
        "BMW", "Audi", "Mercedes", "Lexus", "Infiniti", "Acura", "Hyundai",
        "Kia", "Mazda", "Cadillac", "Buick", "Chrysler", "Lincoln", "Volvo",
        "Mitsubishi", "Porsche", "Jaguar", "Land Rover", "Mini", "Tesla",
        "Hummer", "Isuzu", "Suzuki", "Saab", "Scion", "Fiat"
    ]

    # Pattern: Make Model Year[-Year]
    pattern = re.compile(
        rf"\b({'|'.join(makes)})\s+([A-Za-z0-9]+(?:\s[A-Za-z0-9]+){{0,2}})\s+(\d{{4}})(?:\s*[-–]\s*(\d{{4}}))?",
        re.IGNORECASE
    )

    entries = []
    for match in pattern.finditer(text):
        make = match.group(1).strip()
        model = match.group(2).strip()
        start_year = int(match.group(3))
        end_year = int(match.group(4)) if match.group(4) else start_year
        if end_year < start_year:
            end_year = start_year
        entries.append({
            "year": f"{start_year}-{end_year}" if start_year != end_year else str(start_year),
            "make": make,
            "model": model
        })

    # Fallback: if no explicit make/model matches, attempt to pair makes with year ranges separately
    if not entries:
        year_ranges = re.findall(r"\b(\d{4})(?:\s*[-–]\s*(\d{4}))?\b", text)
        lower = text.lower()
        found_makes = [m for m in makes if m.lower() in lower]
        for (y1, y2) in year_ranges:
            start_year = int(y1)
            end_year = int(y2) if y2 else start_year
            for make in found_makes:
                entries.append({
                    "year": f"{start_year}-{end_year}" if start_year != end_year else str(start_year),
                    "make": make,
                    "model": "Unknown"
                })

    return entries


def build_engine_hint_text(combined_data, manufacturer_data, competitor_data):
    """Aggregate text that might contain engine/fitment keywords."""
    chunks = [
        combined_data.get("title", ""),
        manufacturer_data.get("title", ""),
        manufacturer_data.get("description", ""),
        manufacturer_data.get("fitment_html", ""),
    ]
    for comp in competitor_data:
        chunks.append(comp.get("title", ""))
        chunks.append(comp.get("availability", ""))
    return " ".join([c for c in chunks if c])


def _detect_engine_key(text):
    """Return engine key based on keywords in text."""
    t = text.lower()
    if "powerstroke" in t:
        return "powerstroke"
    if "duramax" in t:
        return "duramax"
    if "cummins" in t:
        return "cummins"
    if "eco diesel" in t.replace("-", " ") or "ecodiesel" in t:
        return "ecodiesel"
    return None


def _engine_for_entry(entry, engine_hint_text):
    """Pick an engine family using fitment entry + text hints."""
    combined = f"{engine_hint_text} {entry.get('make', '')} {entry.get('model', '')}"
    detected = _detect_engine_key(combined)
    if detected:
        return detected

    make = (entry.get("make") or "").lower()
    if "ford" in make:
        return "powerstroke"
    if any(m in make for m in ["chevy", "chevrolet", "gmc", "gm"]):
        return "duramax"
    if any(m in make for m in ["ram", "dodge"]):
        return "cummins"
    if "jeep" in make:
        eco_guess = _detect_engine_key(combined)
        return eco_guess
    return None


def _parse_year_range(year_value):
    """Parse a year or range string into (start, end)."""
    years = re.findall(r"\d{4}", str(year_value))
    if not years:
        return None
    start = int(years[0])
    end = int(years[-1])
    if end < start:
        end = start
    return start, end


def select_tags_from_fitment(fitment_structured, hydrated_tags, engine_hint_text=""):
    """
    Select appropriate tags based on fitment data and hydratedTags.xlsx.

    Args:
        fitment_structured: List of fitment entries
        hydrated_tags: Dict of column -> tags
        engine_hint_text: Text blob for keyword detection
    """
    selected = []
    hydrated_tags = hydrated_tags or {}

    if not fitment_structured:
        return selected

    extra_tags = hydrated_tags.get("extra", [])

    for entry in fitment_structured:
        year_range = _parse_year_range(entry.get("year", ""))
        if not year_range:
            continue
        start_year, end_year = year_range

        engine_key = _engine_for_entry(entry, engine_hint_text)
        col_key = engine_key.lower().replace(" ", "") if engine_key else None

        # Decide which tag pools to search: engine pool if found, otherwise all pools
        pools = []
        if col_key and col_key in hydrated_tags:
            pools.append(hydrated_tags.get(col_key, []))
        else:
            pools.extend(hydrated_tags.values())

        make = (entry.get("make") or "").strip()
        model = (entry.get("model") or "").strip()
        make_l = make.lower()
        model_l = model.lower()
        years = list(range(start_year, end_year + 1))

        for pool in pools:
            for tag in pool:
                tag_lower = tag.lower()

                # Year coverage
                has_year = any(str(y) in tag for y in years)
                has_range = (start_year != end_year and str(start_year) in tag and str(end_year) in tag)
                if not (has_year or has_range):
                    continue

                # Vehicle match
                vehicle_hit = (
                    (make_l and make_l in tag_lower) or
                    (model_l and model_l.split(" ")[0] in tag_lower) or
                    (engine_key and engine_key in tag_lower)
                )
                if not vehicle_hit:
                    continue

                # Prefer exact model tokens when available
                model_tokens = [m for m in re.split(r"[^a-z0-9]+", model_l) if m]
                if model_tokens and not any(tok and tok in tag_lower for tok in model_tokens):
                    # still allow if engine key matches
                    if not engine_key:
                        continue

                if tag not in selected:
                    selected.append(tag)

    # Extra tags: pick up to 3 that match the product text
    if extra_tags:
        text = engine_hint_text.lower()
        extras_added = 0
        for tag in extra_tags:
            if extras_added >= 3:
                break
            words = [w for w in re.split(r"[^a-z0-9]+", tag.lower()) if len(w) >= 4]
            if any(w and w in text for w in words):
                if tag not in selected:
                    selected.append(tag)
                    extras_added += 1

    return selected
