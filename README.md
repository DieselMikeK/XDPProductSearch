# AddProductFinder

A Windows desktop utility for dropshipping teams to investigate and analyze products.

## Features

- Determine if products are active or discontinued by checking manufacturer and competitor sites
- Pull clean product data (title, description, fitment, images)
- Compare products to local price sheets
- Generate cleaned descriptions and tags
- Organized output folders per product

## Installation

1. Create a virtual environment:
```bash
python -m venv venv
venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
python app.py
```

## Project Structure

When you create a new project, the following folder structure is created:

```
AddProductFinder/
├── priceSheets/       # Place your CSV/Excel price sheets here
├── output/            # Generated product analysis folders
├── config/            # Configuration files (vendors.json)
```

## Usage

1. **Start the app**: Run `python app.py`
2. **Create or open project**: Choose to create a new project or open an existing one
3. **Add price sheets**: Place manufacturer price sheets (CSV/Excel) in the `priceSheets` folder
   - Name them after the manufacturer (e.g., `SSBC-USA.csv`, `Bilstein.xlsx`)
4. **Analyze products**:
   - Enter product title and SKU
   - Optionally specify manufacturer (auto-detected from title)
   - Click "Analyze Product"
5. **Review results**:
   - View product status (Active/Discontinued/Unknown)
   - Read generated description and tags
   - Copy content to clipboard
   - Open output folder to see all generated files

## Output Files

For each analyzed product, a folder is created under `output/<manufacturer>_<sku>/`:

- `description.txt` - Generated store description
- `tags.txt` - Selected product tags
- `data.json` - Full structured JSON data
- `images/` - Downloaded product images (if applicable)

## Configuration

### vendors.json

Edit `config/vendors.json` to add or modify manufacturer and competitor sites:

```json
[
  {
    "name": "Manufacturer Name",
    "base_url": "https://example.com",
    "search_url_template": "https://example.com/search?q={query}",
    "product_page_hint": "/products/",
    "type": "manufacturer"
  }
]
```

- `name`: Display name for the vendor
- `base_url`: Root URL of the site
- `search_url_template`: URL pattern for searching (use `{query}` as SKU placeholder)
- `product_page_hint`: URL pattern to help identify product pages
- `type`: "manufacturer" or "competitor"

## LLM Integration

The current version uses placeholder logic in `llm_helpers.py`. To integrate a real LLM (OpenAI, Claude, etc.):

1. Add your API key configuration
2. Replace the `analyze_product_data()` function in `llm_helpers.py`
3. Send the combined product data to the LLM
4. Parse the response into the required format

See comments in `llm_helpers.py` for detailed integration points.

## Packaging with PyInstaller

To create a standalone .exe:

```bash
pyinstaller --onefile --windowed --name AddProductFinder app.py
```

The executable will be in the `dist/` folder.

## Dependencies

- Python 3.11+
- tkinter (built-in)
- requests - HTTP requests
- beautifulsoup4 - HTML parsing
- pandas - Price sheet handling
- openpyxl - Excel file support

## Future Enhancements

- Add Selenium/Playwright support for JavaScript-heavy sites
- Implement actual LLM integration for better content generation
- Add image downloading functionality
- Support for more price sheet formats
- Bulk product analysis
- Export reports to PDF/Excel
