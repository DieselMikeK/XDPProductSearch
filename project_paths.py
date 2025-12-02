"""
Project folder management utilities.
Handles creation, validation, and organization of project directories.
"""

import os
import json
import requests
from pathlib import Path
from urllib.parse import urlparse


def create_new_project(base_folder):
    """
    Create a new AddProductFinder project structure.

    Args:
        base_folder: Parent folder where the project should be created

    Returns:
        Path to the created project root
    """
    project_root = os.path.join(base_folder, "AddProductFinder")

    # Create main folder
    os.makedirs(project_root, exist_ok=True)

    # Create subfolders
    os.makedirs(os.path.join(project_root, "priceSheets"), exist_ok=True)
    os.makedirs(os.path.join(project_root, "output"), exist_ok=True)
    os.makedirs(os.path.join(project_root, "config"), exist_ok=True)

    # Create default vendors.json if it doesn't exist
    vendors_file = os.path.join(project_root, "config", "vendors.json")
    if not os.path.exists(vendors_file):
        default_vendors = [
            {
                "name": "Baja Designs",
                "base_url": "https://www.bajadesigns.com",
                "search_url_template": "https://www.bajadesigns.com/products/?s={query}",
                "product_page_hint": "/products/",
                "type": "manufacturer"
            },
            {
                "name": "SSBC-USA",
                "base_url": "https://ssbc-usa.com",
                "search_url_template": "https://ssbc-usa.com/search?q={query}",
                "product_page_hint": "/products/",
                "type": "manufacturer"
            },
            {
                "name": "KC HiLiTES",
                "base_url": "https://www.kchilites.com",
                "search_url_template": "https://www.kchilites.com/search?q={query}",
                "product_page_hint": "/products/",
                "type": "manufacturer"
            },
            {
                "name": "Rigid Industries",
                "base_url": "https://www.rigidindustries.com",
                "search_url_template": "https://www.rigidindustries.com/search?q={query}",
                "product_page_hint": "/products/",
                "type": "manufacturer"
            },
            {
                "name": "XtremeDiesel",
                "base_url": "https://www.xtremediesel.com",
                "search_url_template": "https://www.xtremediesel.com/xtreme-diesel-performance-xdp-search?q={query}",
                "product_page_hint": "",
                "type": "competitor"
            },
            {
                "name": "4WheelParts",
                "base_url": "https://www.4wheelparts.com",
                "search_url_template": "https://www.4wheelparts.com/search?keywords={query}",
                "product_page_hint": "/p/",
                "type": "competitor"
            }
        ]
        with open(vendors_file, 'w') as f:
            json.dump(default_vendors, f, indent=2)

    return project_root


def validate_existing_project(folder_path):
    """
    Validate that a folder contains a valid AddProductFinder project.

    Args:
        folder_path: Path to check

    Returns:
        (is_valid, message) tuple
    """
    # Check if it looks like a project root
    required_folders = ["priceSheets", "output", "config"]

    missing_folders = []
    for folder_name in required_folders:
        folder = os.path.join(folder_path, folder_name)
        if not os.path.exists(folder):
            missing_folders.append(folder_name)

    if missing_folders:
        return False, f"Missing required folders: {', '.join(missing_folders)}"

    return True, "Valid project"


def get_product_output_folder(project_root, manufacturer, sku):
    """
    Get the output folder path for a specific product.

    Args:
        project_root: Project root path
        manufacturer: Manufacturer name
        sku: Product SKU

    Returns:
        Path to the product's output folder
    """
    # Sanitize folder name (remove special characters)
    safe_manufacturer = "".join(c for c in manufacturer if c.isalnum() or c in ("-", "_"))
    safe_sku = "".join(c for c in sku if c.isalnum() or c in ("-", "_"))

    folder_name = f"{safe_manufacturer}_{safe_sku}"
    return os.path.join(project_root, "output", folder_name)


def ensure_output_folder(output_folder, analysis_result):
    """
    Create the output folder and save all analysis results.

    Args:
        output_folder: Path to the output folder
        analysis_result: Dictionary containing analysis results
    """
    # Create folder structure
    os.makedirs(output_folder, exist_ok=True)
    images_folder = os.path.join(output_folder, "images")
    os.makedirs(images_folder, exist_ok=True)

    # Save description
    description_file = os.path.join(output_folder, "description.txt")
    with open(description_file, 'w', encoding='utf-8') as f:
        f.write(analysis_result["store_description"])

    # Save tags
    tags_file = os.path.join(output_folder, "tags.txt")
    with open(tags_file, 'w', encoding='utf-8') as f:
        f.write("\n".join(analysis_result["selected_tags"]))

    # Save full data as JSON
    data_file = os.path.join(output_folder, "data.json")
    with open(data_file, 'w', encoding='utf-8') as f:
        json.dump(analysis_result, f, indent=2)

    # Download images
    image_urls = analysis_result.get("main_image_urls", [])
    if image_urls:
        print(f"[OUTPUT] Downloading {len(image_urls)} images...")
        _download_images(image_urls, images_folder)


def _download_images(image_urls, images_folder):
    """
    Download images from URLs to the images folder.

    Args:
        image_urls: List of image URLs
        images_folder: Destination folder
    """
    for idx, url in enumerate(image_urls):
        try:
            # Get filename from URL
            parsed = urlparse(url)
            filename = os.path.basename(parsed.path)

            # If no filename, generate one
            if not filename or '.' not in filename:
                ext = '.jpg'  # Default extension
                filename = f"image_{idx+1}{ext}"

            # Ensure unique filename
            filepath = os.path.join(images_folder, filename)
            counter = 1
            base, ext = os.path.splitext(filename)
            while os.path.exists(filepath):
                filepath = os.path.join(images_folder, f"{base}_{counter}{ext}")
                counter += 1

            # Download image
            print(f"[DOWNLOAD] Downloading: {filename}")
            response = requests.get(url, timeout=15)
            response.raise_for_status()

            # Save to file
            with open(filepath, 'wb') as f:
                f.write(response.content)

            print(f"[DOWNLOAD] Saved: {filepath}")

        except Exception as e:
            print(f"[DOWNLOAD ERROR] Failed to download {url}: {str(e)}")
