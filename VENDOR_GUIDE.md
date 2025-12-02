# Vendor Configuration Guide

## Where to Edit Vendors

The vendor list is located at:
```
<YourProject>\AddProductFinder\config\vendors.json
```

OR in your development folder:
```
c:\Users\Mike\Desktop\DPPProductBuilderApp\config\vendors.json
```

## How to Add a New Manufacturer

Add a new entry to the JSON array:

```json
{
  "name": "Manufacturer Name",
  "base_url": "https://www.manufacturerwebsite.com",
  "search_url_template": "https://www.manufacturerwebsite.com/search?q={query}",
  "product_page_hint": "/products/",
  "type": "manufacturer"
}
```

### Field Explanations:

- **name**: Exact manufacturer name (must match what appears in product titles)
- **base_url**: Homepage of the manufacturer
- **search_url_template**: URL for searching products. Use `{query}` where the SKU should go
- **product_page_hint**: Part of the URL that identifies product pages (like `/products/` or `/p/`)
- **type**: Must be `"manufacturer"` for manufacturers, `"competitor"` for retailers

## How to Find the Search URL

1. Go to the manufacturer's website
2. Use their search box to search for a known SKU
3. Look at the URL in your browser
4. Replace the SKU with `{query}`

### Examples:

**Baja Designs:**
- Search for "LP4" → URL is `https://www.bajadesigns.com/search?q=LP4`
- Template: `https://www.bajadesigns.com/search?q={query}`

**Summit Racing:**
- Search for "12345" → URL is `https://www.summitracing.com/search/keyword/12345`
- Template: `https://www.summitracing.com/search/keyword/{query}`

## Pre-Configured Manufacturers

The following manufacturers are already configured:

1. **Baja Designs** - LED lighting
2. **SSBC-USA** - Brake systems
3. **Bilstein** - Suspension
4. **Fox Racing** - Shocks
5. **KC HiLiTES** - Lighting
6. **Rigid Industries** - LED lighting

## Pre-Configured Competitors

1. **XtremeDiesel** - Diesel parts retailer
2. **Summit Racing** - General automotive
3. **4WheelParts** - Truck/Jeep parts
4. **RealTruck** - Truck accessories

## Multi-Word Brand Names

The app automatically recognizes these multi-word brands:

- Baja Designs
- KC HiLiTES
- Rigid Industries
- Vision X
- Warn Industries
- ARB USA
- Factor 55
- Super ATV
- King Shocks
- Fox Racing
- Icon Vehicle Dynamics
- Fabtech Motorsports

To add more, edit the `multi_word_brands` list in `app.py` around line 405.

## Testing Your Configuration

1. Add your manufacturer to `vendors.json`
2. Restart the app
3. Enter a product title containing the manufacturer name
4. The app should auto-detect the manufacturer
5. Click "Analyze Product" and check if it finds the manufacturer site

## Common Issues

**"No vendor configuration found"**
- Make sure the manufacturer name in vendors.json matches what's in your product title
- The matching is case-insensitive and partial (so "Baja" will match "Baja Designs")

**"Product link not found in search results"**
- The search_url_template might be wrong
- The product_page_hint might need adjustment
- The website might use JavaScript (consider using Selenium - see README)

**Scraper returns UNKNOWN**
- The manufacturer's website structure may have changed
- You may need to customize the scraping logic in `scraper.py`
