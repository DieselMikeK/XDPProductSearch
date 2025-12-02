# How to Find the Correct Search URL for Vendors

When adding a new manufacturer to `vendors.json`, you need to find their correct search URL pattern.

## Step-by-Step Process

### 1. Go to the Manufacturer's Website

Navigate to their homepage.

### 2. Use Their Search Function

Find their search box and search for a known product SKU (like "297801").

### 3. Look at the URL After Searching

After the search completes, look at the URL in your browser's address bar.

**Example - Baja Designs:**
```
Search for: 297801
URL becomes: https://www.bajadesigns.com/products/?vid=152844&page=1&s=297801
                                                                    ^^^^^^^^
```

### 4. Identify the Search Parameter

Look for the part of the URL that contains your search term. Common patterns:

| Pattern | Example |
|---------|---------|
| `?s=` | `https://example.com/products/?s=297801` |
| `?q=` | `https://example.com/search?q=297801` |
| `?query=` | `https://example.com/search?query=297801` |
| `?keywords=` | `https://example.com/search?keywords=297801` |
| `?text=` | `https://example.com/search/?text=297801` |
| `/keyword/` | `https://example.com/search/keyword/297801` |

### 5. Simplify the URL

Remove unnecessary parameters (like page numbers, filters, etc.) and keep only the essential search parameter.

**Baja Designs Example:**
```
Original:  https://www.bajadesigns.com/products/?vid=152844&page=1&s=297801
Simplified: https://www.bajadesigns.com/products/?s=297801
```

### 6. Replace the SKU with `{query}`

Replace your test SKU with the placeholder `{query}`.

**Final template:**
```json
"search_url_template": "https://www.bajadesigns.com/products/?s={query}"
```

## Real-World Examples

### Baja Designs
```
Test URL: https://www.bajadesigns.com/products/?vid=152844&page=1&s=297801
Template: https://www.bajadesigns.com/products/?s={query}
```

### Summit Racing
```
Test URL: https://www.summitracing.com/search/keyword/297801/department/interior
Template: https://www.summitracing.com/search/keyword/{query}
```

### 4WheelParts
```
Test URL: https://www.4wheelparts.com/search?keywords=297801&page=1
Template: https://www.4wheelparts.com/search?keywords={query}
```

## Common Mistakes

❌ **Don't include:**
- Page numbers (`page=1`, `p=2`)
- View IDs (`vid=12345`)
- Filters or categories
- Sorting parameters

✅ **Do include:**
- The base path (`/products/`, `/search/`)
- The search parameter (`?s=`, `?q=`)
- Any required static parameters

## Testing Your Template

1. Add the template to `vendors.json`
2. Replace `{query}` with a test SKU manually in your browser
3. Visit the URL and verify it shows search results
4. If it works in the browser, it should work in the app!

## Troubleshooting

**404 Error:**
- Your search URL is wrong
- Try the steps above again

**403 Forbidden:**
- The site blocks automated requests
- May need to add more headers or use Selenium (advanced)

**No Results Found:**
- The scraper might not be finding the product link
- Check the `product_page_hint` setting
- The site might use JavaScript (need Selenium)
