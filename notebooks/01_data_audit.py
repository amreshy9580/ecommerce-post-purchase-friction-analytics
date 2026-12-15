# %% [Cell 1]: Setup and Imports
from pathlib import Path
import os
import pandas as pd

# Automatically locate data/raw
current_dir = Path.cwd()

if (current_dir / "data" / "raw").exists():
    RAW_DATA_PATH = current_dir / "data" / "raw"
elif (current_dir.parent / "data" / "raw").exists():
    RAW_DATA_PATH = current_dir.parent / "data" / "raw"
else:
    raise FileNotFoundError("Could not locate 'data/raw'. Ensure Spyder working directory is set to 'ecommerce_friction_analytics'.")

print(f"Target raw data directory: {RAW_DATA_PATH.resolve()}\n")


# %% [Cell 2]: Line Counter and Audit Functions
def count_file_lines(file_path):
    """
    Fast binary buffer line counter.
    Reads in 1MB chunks without overloading system memory.
    """
    total_lines = 0
    with open(file_path, "rb") as f:
        buffer_size = 1024 * 1024
        read_chunk = f.raw.read
        chunk = read_chunk(buffer_size)
        while chunk:
            total_lines += chunk.count(b"\n")
            chunk = read_chunk(buffer_size)
    return total_lines


def audit_raw_data(directory_path):
    audit_data = []
    csv_files = sorted(directory_path.glob("*.csv"))

    if not csv_files:
        print("Warning: No CSV files found in 'data/raw'!")
        return pd.DataFrame()

    for file in csv_files:
        # File size in MB
        size_mb = file.stat().st_size / (1024 * 1024)

        # Row count (total lines minus header)
        total_lines = count_file_lines(file)
        row_count = max(0, total_lines - 1)

        # Inspect column count using 1 row
        sample_df = pd.read_csv(file, nrows=1, encoding="utf-8", encoding_errors="replace")
        col_count = len(sample_df.columns)

        audit_data.append({
            "File Name": file.name,
            "Size (MB)": round(size_mb, 2),
            "Row Count": row_count,
            "Col Count": col_count
        })

    return pd.DataFrame(audit_data)


# %% [Cell 3]: Execute and Verify Required 9 Files
audit_df = audit_raw_data(RAW_DATA_PATH)

expected_files = {
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "product_category_name_translation.csv"
}

found_files = set(audit_df["File Name"].tolist()) if not audit_df.empty else set()
missing_files = expected_files - found_files

print(f"Total CSVs Detected: {len(found_files)} / 9")
if missing_files:
    print(f"MISSING FILES: {missing_files}\n")
else:
    print("STATUS: All 9 required files are present and verified!\n")

# Display complete audit table
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 1000)
print(audit_df.to_string(index=False))