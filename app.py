"""
AddProductFinder - Main GUI Application
A Windows desktop utility for dropshipping product analysis.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import os
import threading
import webbrowser
from pathlib import Path

from project_paths import (
    create_new_project,
    validate_existing_project,
    get_product_output_folder,
    ensure_output_folder
)
from price_sheets import find_and_load_price_sheet, get_product_pricing
from scraper import scrape_product_data
from llm_helpers import analyze_product_data


class AddProductFinderApp:
    """Main application class for AddProductFinder GUI."""

    def __init__(self, root):
        self.root = root
        self.root.title("AddProductFinder")
        self.root.geometry("1000x800")

        self.project_root = None
        self.current_product_data = None
        self.current_output_folder = None

        # Show start screen
        self.show_start_screen()

    def show_start_screen(self):
        """Display the initial project selection screen."""
        # Clear window
        for widget in self.root.winfo_children():
            widget.destroy()

        # Center frame
        center_frame = ttk.Frame(self.root, padding="50")
        center_frame.pack(expand=True)

        # Title
        title_label = ttk.Label(
            center_frame,
            text="AddProductFinder",
            font=("Arial", 24, "bold")
        )
        title_label.pack(pady=20)

        # Buttons
        new_project_btn = ttk.Button(
            center_frame,
            text="New Project",
            command=self.create_new_project,
            width=30
        )
        new_project_btn.pack(pady=10)

        open_project_btn = ttk.Button(
            center_frame,
            text="Open Existing Project",
            command=self.open_existing_project,
            width=30
        )
        open_project_btn.pack(pady=10)

    def create_new_project(self):
        """Create a new project folder structure."""
        folder = filedialog.askdirectory(title="Select folder for new project")
        if not folder:
            return

        try:
            project_root = create_new_project(folder)
            self.project_root = project_root

            # Ask if user wants to open the priceSheets folder
            price_sheets_folder = os.path.join(project_root, "priceSheets")
            result = messagebox.askyesno(
                "Project Created Successfully",
                f"Project created at:\n{project_root}\n\n"
                f"Would you like to open the 'priceSheets' folder now?\n"
                f"(You can add your manufacturer CSV/Excel files there)"
            )

            if result:
                # Open the priceSheets folder in Windows Explorer
                webbrowser.open(price_sheets_folder)

            self.show_main_screen()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to create project:\n{str(e)}")

    def open_existing_project(self):
        """Open an existing project folder."""
        folder = filedialog.askdirectory(title="Select existing AddProductFinder folder")
        if not folder:
            return

        is_valid, message = validate_existing_project(folder)
        if not is_valid:
            messagebox.showerror("Invalid Project", message)
            return

        self.project_root = folder
        messagebox.showinfo("Success", f"Opened project:\n{folder}")
        self.show_main_screen()

    def show_main_screen(self):
        """Display the main application screen."""
        # Clear window
        for widget in self.root.winfo_children():
            widget.destroy()

        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # === TOP SECTION: Product Input ===
        input_frame = ttk.LabelFrame(main_frame, text="Product Input", padding="10")
        input_frame.pack(fill=tk.X, pady=(0, 10))

        # Product Title
        ttk.Label(input_frame, text="Product Title:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.title_entry = ttk.Entry(input_frame, width=60)
        self.title_entry.grid(row=0, column=1, columnspan=2, sticky=tk.W, pady=5, padx=5)

        # SKU
        ttk.Label(input_frame, text="SKU:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.sku_entry = ttk.Entry(input_frame, width=30)
        self.sku_entry.grid(row=1, column=1, sticky=tk.W, pady=5, padx=5)

        # Manufacturer
        ttk.Label(input_frame, text="Manufacturer:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.manufacturer_entry = ttk.Entry(input_frame, width=30)
        self.manufacturer_entry.grid(row=2, column=1, sticky=tk.W, pady=5, padx=5)
        ttk.Label(input_frame, text="(auto-detected from title, can override)", font=("Arial", 8)).grid(
            row=2, column=2, sticky=tk.W, pady=5
        )

        # Analyze button
        self.analyze_btn = ttk.Button(
            input_frame,
            text="Analyze Product",
            command=self.analyze_product
        )
        self.analyze_btn.grid(row=3, column=1, sticky=tk.W, pady=10)

        # Progress label
        self.progress_label = ttk.Label(input_frame, text="", foreground="blue")
        self.progress_label.grid(row=3, column=2, sticky=tk.W, pady=10, padx=5)

        # === MIDDLE SECTION: Results ===
        results_frame = ttk.Frame(main_frame)
        results_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        # Left panel: Status
        left_frame = ttk.LabelFrame(results_frame, text="Product Status", padding="10")
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        ttk.Label(left_frame, text="Manufacturer:").pack(anchor=tk.W)
        self.manufacturer_label = ttk.Label(left_frame, text="—", font=("Arial", 10, "bold"))
        self.manufacturer_label.pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(left_frame, text="Overall Status:").pack(anchor=tk.W)
        self.status_label = ttk.Label(left_frame, text="—", font=("Arial", 12, "bold"), foreground="gray")
        self.status_label.pack(anchor=tk.W, pady=(0, 5))

        self.reason_label = ttk.Label(left_frame, text="", wraplength=350, justify=tk.LEFT)
        self.reason_label.pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(left_frame, text="Source Checks:").pack(anchor=tk.W)
        self.sources_text = scrolledtext.ScrolledText(left_frame, height=15, width=45, state=tk.DISABLED)
        self.sources_text.pack(fill=tk.BOTH, expand=True)

        # Right panel: Generated content
        right_frame = ttk.LabelFrame(results_frame, text="Generated Content", padding="10")
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        ttk.Label(right_frame, text="Store Description (editable):").pack(anchor=tk.W)
        self.description_text = scrolledtext.ScrolledText(right_frame, height=20, width=50)
        self.description_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        ttk.Label(right_frame, text="Selected Tags:").pack(anchor=tk.W)
        self.tags_text = scrolledtext.ScrolledText(right_frame, height=5, width=50)
        self.tags_text.pack(fill=tk.BOTH, expand=True)

        # === BOTTOM SECTION: Actions ===
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.pack(fill=tk.X)

        # Output folder label
        self.output_label = ttk.Label(bottom_frame, text="Output: —", foreground="gray")
        self.output_label.pack(anchor=tk.W, pady=(0, 10))

        # Action buttons
        button_frame = ttk.Frame(bottom_frame)
        button_frame.pack(fill=tk.X)

        self.open_folder_btn = ttk.Button(
            button_frame,
            text="Open Output Folder",
            command=self.open_output_folder,
            state=tk.DISABLED
        )
        self.open_folder_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.copy_desc_btn = ttk.Button(
            button_frame,
            text="Copy Description",
            command=self.copy_description,
            state=tk.DISABLED
        )
        self.copy_desc_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.copy_tags_btn = ttk.Button(
            button_frame,
            text="Copy Tags",
            command=self.copy_tags,
            state=tk.DISABLED
        )
        self.copy_tags_btn.pack(side=tk.LEFT, padx=(0, 5))

        # Back to start
        ttk.Button(
            button_frame,
            text="Back to Start",
            command=self.show_start_screen
        ).pack(side=tk.RIGHT)

    def analyze_product(self):
        """Analyze the product - main workflow."""
        # Validate inputs
        title = self.title_entry.get().strip()
        sku = self.sku_entry.get().strip()

        if not title or not sku:
            messagebox.showwarning("Missing Input", "Please provide both Product Title and SKU.")
            return

        # Determine manufacturer
        manufacturer = self.manufacturer_entry.get().strip()
        if not manufacturer:
            # Auto-detect from title - try to be smart about multi-word brands
            manufacturer = self._extract_manufacturer_from_title(title)
            self.manufacturer_entry.delete(0, tk.END)
            self.manufacturer_entry.insert(0, manufacturer)

        # Run analysis in background thread
        self.analyze_btn.config(state=tk.DISABLED)
        self.progress_label.config(text="Analyzing...")

        thread = threading.Thread(
            target=self._analyze_product_thread,
            args=(title, sku, manufacturer),
            daemon=True
        )
        thread.start()

    def _analyze_product_thread(self, title, sku, manufacturer):
        """Background thread for product analysis."""
        try:
            # Step 1: Load price sheet
            self._update_progress("Loading price sheet...")
            price_sheet_path = os.path.join(self.project_root, "priceSheets")
            price_sheet_df = find_and_load_price_sheet(price_sheet_path, manufacturer)

            # Allow analysis to continue even without price sheet
            if price_sheet_df is None:
                print(f"[DEBUG] No price sheet found for {manufacturer}")
                pricing_data = {"sku": sku, "found": False}
            else:
                pricing_data = get_product_pricing(price_sheet_df, sku)
                print(f"[DEBUG] Pricing data loaded: {pricing_data}")

            # Step 2: Scrape web data
            self._update_progress("Scraping manufacturer and competitor sites...")
            config_path = os.path.join(self.project_root, "config", "vendors.json")
            print(f"[DEBUG] Config path: {config_path}")
            print(f"[DEBUG] Config exists: {os.path.exists(config_path)}")

            scraped_data = scrape_product_data(config_path, manufacturer, sku)
            print(f"[DEBUG] Scraped data: {scraped_data}")

            # Step 3: Analyze with LLM helper (placeholder)
            self._update_progress("Analyzing data...")
            combined_data = {
                "title": title,
                "sku": sku,
                "manufacturer": manufacturer,
                "pricing": pricing_data,
                "scraped": scraped_data
            }

            analysis_result = analyze_product_data(combined_data)
            print(f"[DEBUG] Analysis result status: {analysis_result.get('overall_status')}")

            # Step 4: Save to output folder
            self._update_progress("Saving results...")
            output_folder = get_product_output_folder(self.project_root, manufacturer, sku)
            ensure_output_folder(output_folder, analysis_result)

            # Step 5: Update UI
            self.current_product_data = analysis_result
            self.current_output_folder = output_folder
            self.root.after(0, lambda: self._display_results(analysis_result, output_folder))

        except Exception as e:
            import traceback
            error_details = traceback.format_exc()
            print(f"[ERROR] {error_details}")
            self.root.after(0, lambda: messagebox.showerror(
                "Analysis Error",
                f"An error occurred during analysis:\n{str(e)}\n\nCheck console for details."
            ))
        finally:
            self._analysis_complete()

    def _update_progress(self, message):
        """Update progress label from background thread."""
        self.root.after(0, lambda: self.progress_label.config(text=message))

    def _analysis_complete(self):
        """Re-enable UI after analysis."""
        self.root.after(0, lambda: self.analyze_btn.config(state=tk.NORMAL))
        self.root.after(0, lambda: self.progress_label.config(text=""))

    def _display_results(self, analysis_result, output_folder):
        """Display analysis results in the UI."""
        # Manufacturer and status
        self.manufacturer_label.config(text=analysis_result["manufacturer"])

        status = analysis_result["overall_status"]
        status_color = {
            "ACTIVE": "green",
            "DISCONTINUED": "red",
            "UNKNOWN": "orange"
        }.get(status, "gray")
        self.status_label.config(text=status, foreground=status_color)
        self.reason_label.config(text=analysis_result["overall_reason"])

        # Source checks
        self.sources_text.config(state=tk.NORMAL)
        self.sources_text.delete("1.0", tk.END)
        for site, info in analysis_result["competitor_statuses"].items():
            self.sources_text.insert(tk.END, f"{site}:\n")
            self.sources_text.insert(tk.END, f"  Status: {info['status']}\n")
            self.sources_text.insert(tk.END, f"  Reason: {info['reason']}\n\n")
        self.sources_text.config(state=tk.DISABLED)

        # Description
        self.description_text.delete("1.0", tk.END)
        self.description_text.insert("1.0", analysis_result["store_description"])

        # Tags
        self.tags_text.delete("1.0", tk.END)
        self.tags_text.insert("1.0", "\n".join(analysis_result["selected_tags"]))

        # Output folder
        self.output_label.config(text=f"Output: {output_folder}")

        # Enable buttons
        self.open_folder_btn.config(state=tk.NORMAL)
        self.copy_desc_btn.config(state=tk.NORMAL)
        self.copy_tags_btn.config(state=tk.NORMAL)

    def open_output_folder(self):
        """Open the output folder in Windows Explorer."""
        if self.current_output_folder and os.path.exists(self.current_output_folder):
            webbrowser.open(self.current_output_folder)
        else:
            messagebox.showwarning("Not Available", "Output folder not available.")

    def copy_description(self):
        """Copy description to clipboard."""
        description = self.description_text.get("1.0", tk.END).strip()
        self.root.clipboard_clear()
        self.root.clipboard_append(description)
        messagebox.showinfo("Copied", "Description copied to clipboard!")

    def copy_tags(self):
        """Copy tags to clipboard."""
        tags = self.tags_text.get("1.0", tk.END).strip()
        self.root.clipboard_clear()
        self.root.clipboard_append(tags)
        messagebox.showinfo("Copied", "Tags copied to clipboard!")

    def _extract_manufacturer_from_title(self, title):
        """
        Extract manufacturer name from product title by matching against vendor list.
        Uses the vendor configuration as the source of truth for manufacturer names.

        Args:
            title: Product title string

        Returns:
            Extracted manufacturer name (from vendors.json if matched)
        """
        if not title:
            return ""

        # Load vendor list to use as source of truth
        config_path = os.path.join(self.project_root, "config", "vendors.json")
        if not os.path.exists(config_path):
            # Fallback to first word if no vendor config
            return title.split()[0] if title else ""

        try:
            import json
            with open(config_path, 'r') as f:
                vendors = json.load(f)
        except:
            # Fallback to first word if config can't be loaded
            return title.split()[0] if title else ""

        title_upper = title.upper()

        # Get all manufacturer names from vendor list
        manufacturer_vendors = [v for v in vendors if v.get("type") == "manufacturer"]

        # Sort by name length (longest first) to match multi-word brands before single words
        # e.g., "Baja Designs" should match before "Baja"
        manufacturer_vendors.sort(key=lambda v: len(v["name"]), reverse=True)

        # Try to find a manufacturer that appears in the title
        for vendor in manufacturer_vendors:
            vendor_name = vendor["name"]
            # Check if vendor name appears in title (case-insensitive)
            if vendor_name.upper() in title_upper:
                print(f"[DEBUG] Matched vendor '{vendor_name}' from title")
                return vendor_name

            # Also try fuzzy matching (e.g., "Baha" -> "Baja Designs")
            # Check if any word in the title is similar to the start of the vendor name
            title_words = title.split()
            vendor_words = vendor_name.split()

            # If first word of title is close to first word of vendor name
            if title_words and vendor_words:
                title_first = title_words[0].upper()
                vendor_first = vendor_words[0].upper()

                # Calculate simple similarity (how many characters match at the start)
                # "BAHA" vs "BAJA" -> 2 out of 4 match (BA)
                min_len = min(len(title_first), len(vendor_first))
                matches = sum(1 for i in range(min_len) if title_first[i] == vendor_first[i])

                # If at least 50% of characters match OR first 2 letters match
                if (matches >= min_len * 0.5 or
                    (min_len >= 2 and title_first[:2] == vendor_first[:2])):
                    print(f"[DEBUG] Fuzzy matched '{title_first}' to vendor '{vendor_name}' (similarity: {matches}/{min_len})")
                    return vendor_name

        # No vendor match found - return first word as fallback
        fallback = title.split()[0] if title else ""
        print(f"[DEBUG] No vendor match found, using fallback: '{fallback}'")
        return fallback


def main():
    """Entry point for the application."""
    root = tk.Tk()
    app = AddProductFinderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
