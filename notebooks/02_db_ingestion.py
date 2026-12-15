# -*- coding: utf-8 -*-
"""
Created on Sat Oct 31 20:02:55 2026

@author: DELL
"""

# %% [Cell 1]: Setup, Imports & Database Connection
import time
from pathlib import Path
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

# -----------------------------------------------------------------------------
# DATABASE CREDENTIALS (Update with your MySQL root password)
# -----------------------------------------------------------------------------
DB_USER = "root"
DB_PASSWORD = "DB_PASSWORD"  # <-- ENTER YOUR MYSQL PASSWORD HERE
DB_HOST = "localhost"
DB_PORT = "3306"
DB_NAME = "ecommerce_friction"

# Build MySQL Connection URI
DATABASE_URI = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"

try:
    engine = create_engine(DATABASE_URI, pool_pre_ping=True)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT DATABASE();"))
        print(f"Connected to MySQL Database: {result.scalar()}\n")
except Exception as e:
    raise ConnectionError(
        f"Connection failed! Check your password and ensure MySQL server is running.\nError: {e}"
    )

# Automatically locate data/raw folder
current_dir = Path.cwd()
if (current_dir / "data" / "raw").exists():
    RAW_DATA_PATH = current_dir / "data" / "raw"
elif (current_dir.parent / "data" / "raw").exists():
    RAW_DATA_PATH = current_dir.parent / "data" / "raw"
else:
    raise FileNotFoundError("Could not find 'data/raw' folder. Check working directory in Spyder.")

print(f"Raw data directory: {RAW_DATA_PATH.resolve()}\n")


# %% [Cell 2]: Ingestion Specifications & Ordered Table List
# Order matters: Lookup & Dimension tables first, Fact tables second
TABLE_SPECS = [
    {
        "csv": "product_category_name_translation.csv",
        "table": "product_category_name_translation",
        "dates": []
    },
    {
        "csv": "olist_customers_dataset.csv",
        "table": "olist_customers",
        "dates": []
    },
    {
        "csv": "olist_sellers_dataset.csv",
        "table": "olist_sellers",
        "dates": []
    },
    {
        "csv": "olist_products_dataset.csv",
        "table": "olist_products",
        "dates": []
    },
    {
        "csv": "olist_orders_dataset.csv",
        "table": "olist_orders",
        "dates": [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date"
        ]
    },
    {
        "csv": "olist_order_items_dataset.csv",
        "table": "olist_order_items",
        "dates": ["shipping_limit_date"]
    },
    {
        "csv": "olist_order_payments_dataset.csv",
        "table": "olist_order_payments",
        "dates": []
    },
    {
        "csv": "olist_order_reviews_dataset.csv",
        "table": "olist_order_reviews",
        "dates": ["review_creation_date", "review_answer_timestamp"]
    },
    {
        "csv": "olist_geolocation_dataset.csv",
        "table": "olist_geolocation",
        "dates": [],
        "chunksize": 100000  # Stream in batches of 100k rows
    }
]


# %% [Cell 3]: Fast Batch Ingestion Engine
print("Starting high-speed database ingestion...\n" + "=" * 65)
start_total_time = time.time()

for item in TABLE_SPECS:
    file_path = RAW_DATA_PATH / item["csv"]
    table_name = item["table"]
    date_cols = item.get("dates", [])
    chunksize = item.get("chunksize", None)

    print(f"Loading '{item['csv']}' -> Table: '{table_name}'...")
    start_time = time.time()

    # Clear table first to avoid duplicate key errors if re-run
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {table_name};"))

    if chunksize:
        # Stream massive tables (like olist_geolocation) in chunks
        total_inserted = 0
        for chunk in pd.read_csv(file_path, chunksize=chunksize, encoding="utf-8", encoding_errors="replace"):
            if "geolocation_zip_code_prefix" in chunk.columns:
                chunk["geolocation_zip_code_prefix"] = (
                    chunk["geolocation_zip_code_prefix"].astype(str).str.zfill(5)
                )

            chunk.to_sql(
                name=table_name,
                con=engine,
                if_exists="append",
                index=False,
                method="multi"
            )
            total_inserted += len(chunk)
            print(f"  --> Inserted {total_inserted:,} rows...")
    else:
        # Standard ingestion for regular tables
        df = pd.read_csv(file_path, encoding="utf-8", encoding_errors="replace")

        # Parse date columns & convert invalid/missing dates to NULL (None)
        for col in date_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")

        # Preserve leading zeros in Brazilian zip codes
        for col in ["customer_zip_code_prefix", "seller_zip_code_prefix"]:
            if col in df.columns:
                df[col] = df[col].astype(str).str.zfill(5)

        # Replace NaN/NaT with None so MySQL receives clean SQL NULLs
        df = df.replace({np.nan: None})

        # Insert in bulk batches of 10,000 rows
        df.to_sql(
            name=table_name,
            con=engine,
            if_exists="append",
            index=False,
            chunksize=10000,
            method="multi"
        )

    elapsed = round(time.time() - start_time, 2)
    print(f"  Finished '{table_name}' in {elapsed}s.\n")

total_elapsed = round(time.time() - start_total_time, 2)
print("=" * 65)
print(f"ALL 9 TABLES INGESTED SUCCESSFULLY IN {total_elapsed} SECONDS!\n")


# %% [Cell 4]: Post-Ingestion Audit & Row Count Verification
print("Running Post-Ingestion Audit (MySQL vs CSV comparison):\n")

audit_results = []
with engine.connect() as conn:
    for item in TABLE_SPECS:
        tbl = item["table"]
        csv_file = RAW_DATA_PATH / item["csv"]

        # Count rows in MySQL
        db_count = conn.execute(text(f"SELECT COUNT(*) FROM {tbl};")).scalar()

        # Count rows in CSV (lines - 1 header)
        with open(csv_file, "rb") as f:
            csv_count = sum(1 for _ in f) - 1

        match = "Match" if db_count == csv_count else "Mismatch"
        audit_results.append({
            "Table Name": tbl,
            "CSV Rows": csv_count,
            "MySQL Rows": db_count,
            "Status": match
        })

verification_df = pd.DataFrame(audit_results)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 1000)
print(verification_df.to_string(index=False))


