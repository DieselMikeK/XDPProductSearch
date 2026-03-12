"""
Price sheet loading and querying utilities.
Handles CSV/Excel price sheets from manufacturers.
"""

import os
import pandas as pd
from pathlib import Path
from tkinter import filedialog, messagebox


def find_and_load_price_sheet(price_sheet_folder, manufacturer):
    """
    Find and load the price sheet for a given manufacturer.

    Args:
        price_sheet_folder: Path to the priceSheets folder
        manufacturer: Manufacturer name to search for

    Returns:
        (pandas DataFrame or None, file_path or None)
    """
    # Look for files matching the manufacturer name
    matching_files = []

    if not os.path.exists(price_sheet_folder):
        return None, None

    for filename in os.listdir(price_sheet_folder):
        # Check if filename starts with manufacturer name
        name_without_ext = os.path.splitext(filename)[0]
        if name_without_ext.upper() == manufacturer.upper():
            matching_files.append(filename)

    if len(matching_files) == 0:
        # No match found - let user select manually
        file_path = filedialog.askopenfilename(
            title=f"Select price sheet for {manufacturer}",
            initialdir=price_sheet_folder,
            filetypes=[
                ("CSV files", "*.csv"),
                ("Excel files", "*.xlsx;*.xls"),
                ("All files", "*.*")
            ]
        )
        if not file_path:
            return None, None
        return _load_price_sheet_file(file_path)

    elif len(matching_files) == 1:
        # Exact match found
        file_path = os.path.join(price_sheet_folder, matching_files[0])
        return _load_price_sheet_file(file_path)

    else:
        # Multiple matches - let user choose
        file_path = filedialog.askopenfilename(
            title=f"Multiple price sheets found for {manufacturer}. Please select one:",
            initialdir=price_sheet_folder,
            filetypes=[
                ("CSV files", "*.csv"),
                ("Excel files", "*.xlsx;*.xls"),
                ("All files", "*.*")
            ]
        )
        if not file_path:
            return None, None
        return _load_price_sheet_file(file_path)


def _load_price_sheet_file(file_path):
    """
    Load a price sheet file (CSV or Excel).

    Args:
        file_path: Path to the file

    Returns:
        (pandas DataFrame or None, file_path) on error returns (None, None)
    """
    try:
        ext = os.path.splitext(file_path)[1].lower()

        if ext == '.csv':
            # Try different encodings
            for encoding in ['utf-8', 'latin-1', 'cp1252']:
                try:
                    df = pd.read_csv(file_path, encoding=encoding)
                    return df, file_path
                except UnicodeDecodeError:
                    continue
            # If all encodings fail
            raise ValueError("Could not decode CSV file with common encodings")

        elif ext in ['.xlsx', '.xls']:
            df = pd.read_excel(file_path)
            return df, file_path

        else:
            raise ValueError(f"Unsupported file format: {ext}")

    except Exception as e:
        messagebox.showerror("Error Loading Price Sheet", f"Failed to load {file_path}:\n{str(e)}")
        return None, None


def get_product_pricing(price_sheet_df, sku):
    """
    Look up pricing information for a specific SKU.
    Supports partial matching (e.g., "297801" matches "297801-FGXX").

    Args:
        price_sheet_df: pandas DataFrame containing price sheet
        sku: Product SKU to look up

    Returns:
        Dictionary with pricing data, or empty dict if not found
    """
    if price_sheet_df is None or price_sheet_df.empty:
        return {}

    # Normalize column names (preserve originals for mapping)
    df = price_sheet_df.copy()
    original_columns = df.columns.tolist()
    df.columns = df.columns.str.strip().str.upper()

    print(f"[PRICE_SHEET] Searching for SKU '{sku}' in {len(df)} rows")
    print(f"[PRICE_SHEET] Available columns: {', '.join(df.columns[:10])}")  # Show first 10

    # Search ALL columns for SKU (partial match)
    matching_row_idx = None
    matched_column = None

    for col in df.columns:
        # Convert column to string and search for SKU anywhere in the value
        for idx, value in df[col].items():
            value_str = str(value).strip()
            # Check if SKU appears in this cell (case-insensitive, partial match)
            if sku.upper() in value_str.upper():
                matching_row_idx = idx
                matched_column = col
                print(f"[PRICE_SHEET] Found SKU '{sku}' in column '{col}': '{value_str}'")
                break
        if matching_row_idx is not None:
            break

    if matching_row_idx is None:
        print(f"[PRICE_SHEET] SKU '{sku}' not found in any column")
        return {"sku": sku, "found": False}

    # Get the matching row
    row = df.iloc[matching_row_idx]

    # Extract data with fuzzy column matching
    result = {
        "sku": sku,
        "found": True,
        "matched_in_column": matched_column
    }

    # Fuzzy match for common pricing fields
    def find_column_fuzzy(keywords):
        """Find column that contains any of the keywords."""
        for col in df.columns:
            col_upper = col.upper().replace('_', '').replace('-', '').replace(' ', '')
            for keyword in keywords:
                if keyword in col_upper:
                    return col
        return None

    # Map common fields with fuzzy matching
    field_mappings = {
        "cost": ["COST", "DEALERCOST", "DEALER", "WHOLESALE", "OURPRICE"],
        "map": ["MAP", "MAPPRICE", "MINPRICE", "MINIMUM"],
        "msrp": ["MSRP", "RETAIL", "LIST", "LISTPRICE"],
        "upc": ["UPC", "BARCODE", "EAN", "GTIN"],
        "image_url": ["IMAGE", "IMG", "IMGSRC", "PHOTO", "PICTURE"],
        "description": ["DESCRIPTION", "DESC", "PRODUCTDESC"],
        "mfg_sku": ["MFGSKU", "MANUFACTURERSKU", "ORIGINALSKU", "MFG"]
    }

    for result_key, keywords in field_mappings.items():
        col = find_column_fuzzy(keywords)
        if col:
            value = row[col]
            if pd.notna(value):
                result[result_key] = value
                print(f"[PRICE_SHEET] Mapped '{result_key}' from column '{col}': {value}")

    # Include ALL other columns as-is (preserve all data)
    for col in df.columns:
        col_lower = col.lower().replace(' ', '_').replace('-', '_')
        if col_lower not in result:
            value = row[col]
            if pd.notna(value):
                result[col_lower] = value

    print(f"[PRICE_SHEET] Extracted {len(result)} fields from price sheet")
    return result
