# -*- coding: utf-8 -*-
"""
Created on Fri Nov 27 17:52:18 2026

@author: DELL
"""

# %% [Cell 1]: Import Orders CSV, Reconcile Row Count & Check Outliers
import pandas as pd

# TODO 1: Load 'olist_orders_dataset.csv' from the '../data/raw/' folder
orders = pd.read_csv("../data/raw/olist_orders_dataset.csv")

# Convert date columns from plain text to real datetime objects
orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"])

# TODO 2: Convert 'order_delivered_customer_date' to datetime (follow the line above)
orders["order_delivered_customer_date"] = pd.to_datetime(orders["order_delivered_customer_date"])

# TODO 3: Filter for delivered orders where 'order_delivered_customer_date' is NOT null
df = orders[
    (orders["order_status"] == "delivered") & 
    (orders["order_delivered_customer_date"].notna())
].copy()

print(f"Reconciled Delivered Orders: {len(df):,}")  # Target: 96,470

# TODO 4: Create 'actual_delivery_days' (delivered date minus purchase date, then .dt.days)
df["actual_delivery_days"] = (df["order_delivered_customer_date"] - df["order_purchase_timestamp"]).dt.days

# TODO 5: Calculate Mean, Median, Q1 (0.25), Q3 (0.75), IQR, Upper Fence & Outlier %
mean_days = df["actual_delivery_days"].mean()
median_days =  df["actual_delivery_days"].median()
q1 = df["actual_delivery_days"].quantile(0.25)
q3 = df["actual_delivery_days"].quantile(0.75)
iqr = q3 - q1
upper_fence = q3 + (1.5 * iqr)
outlier_pct = (df["actual_delivery_days"] > upper_fence).mean() * 100

print(f"Mean Delivery Days   : {mean_days:.2f}")
print(f"Median Delivery Days : {median_days:.2f}")
print(f"IQR                  : {iqr:.2f} days")
print(f"Upper Outlier Fence  : {upper_fence:.2f} days")
print(f"Outlier Orders (%)   : {outlier_pct:.2f}%")

# %% [Cell 2]: Plot Delivery Skewness & Merge Order Items for Freight Burden
import matplotlib.pyplot as plt
import seaborn as sns

# 1. Plot Histogram of Actual Delivery Days (clipped at 60 days so extreme tails don't squash the chart)
plt.figure(figsize=(9, 5))
sns.histplot(df["actual_delivery_days"].clip(upper=60), bins=30, kde=True, color="#2b5c8f")

plt.axvline(mean_days, color="#d95f02", linestyle="--", linewidth=2, label=f"Mean: {mean_days:.2f} days")

# TODO 1: Add a solid green vertical line for 'median_days' (follow the plt.axvline pattern above)
plt.axvline(median_days, color="#1b9e77", linestyle="--", linewidth=2, label=f"Median: {median_days:.2f} days")

plt.title("Distribution of Actual Delivery Days (Right-Skewed)")
plt.xlabel("Days from Purchase to Delivery (Clipped at 60 Days)")
plt.ylabel("Order Count")
plt.legend()
plt.tight_layout()
plt.show()

# 2. Load Order Items & Prevent Multi-Item Row Duplication
# TODO 2: Read '../data/raw/olist_order_items_dataset.csv' into 'items'
items = pd.read_csv("../data/raw/olist_order_items_dataset.csv")

# TODO 3: Group 'items' by 'order_id' (with as_index=False) and sum 'price' and 'freight_value'
item_totals = items.groupby("order_id", as_index=False)[["price", "freight_value"]].sum()

# TODO 4: Merge 'df' with 'item_totals' on 'order_id' using an inner join
df = df.merge(item_totals, on = "order_id", how = "inner" )

print(f"Rows after merge (must still be 96,470): {len(df):,}")

# TODO 5: Create 'freight_to_price_pct' ((freight_value / price) * 100) and find its Mean & Median
df["freight_to_price_pct"] = (df["freight_value"] / df["price"])*100
freight_mean = ((df["freight_value"] / df["price"])*100).mean()
freight_median = ((df["freight_value"] / df["price"])*100).median()

print(f"Mean Freight-to-Price (%)   : {freight_mean:.2f}%")
print(f"Median Freight-to-Price (%) : {freight_median:.2f}%")

# %% [Cell 3]: Bivariate Friction — Does High Shipping Cost Make Delays Worse?
import pandas as pd

# Safety check: make sure price & freight are merged into 'df'
if "freight_to_price_pct" not in df.columns:
    items = pd.read_csv("../data/raw/olist_order_items_dataset.csv")
    item_totals = items.groupby("order_id", as_index=False)[["price", "freight_value"]].sum()
    df = df.merge(item_totals, on="order_id", how="inner")
    df["freight_to_price_pct"] = (df["freight_value"] / df["price"]) * 100

print(f"Mean Freight-to-Price (%)   : {df['freight_to_price_pct'].mean():.2f}%")
print(f"Median Freight-to-Price (%) : {df['freight_to_price_pct'].median():.2f}%\n")

# 1. Load reviews and attach average review_score per order
reviews = pd.read_csv("../data/raw/olist_order_reviews_dataset.csv")
order_reviews = reviews.groupby("order_id", as_index=False)["review_score"].mean()
df = df.drop(columns=["review_score"], errors="ignore").merge(order_reviews, on="order_id", how="left")

# 2. Mark whether each order was Delayed (1) or On-Time (0)
df["order_estimated_delivery_date"] = pd.to_datetime(df["order_estimated_delivery_date"])
df["is_delayed"] = (df["order_delivered_customer_date"] > df["order_estimated_delivery_date"]).astype(int)

# 3. Group shipping cost % into 4 buckets (like SQL CASE WHEN)
bins = [0, 15, 30, 50, float("inf")]
labels = ["1. Low (<15%)", "2. Moderate (15-30%)", "3. High (30-50%)", "4. Extreme (>50%)"]
df["freight_tier"] = pd.cut(df["freight_to_price_pct"], bins=bins, labels=labels)

# 4. Calculate average review score for each bucket (On-Time vs. Delayed)
grouped = df.groupby(["freight_tier", "is_delayed"], observed=False)["review_score"].mean()
freight_matrix = grouped.unstack()
freight_matrix.columns = ["OnTime_Avg_Score", "Delayed_Avg_Score"]

# 5. Calculate how many stars are lost when an order is delayed
freight_matrix["Score_Drop"] = freight_matrix["OnTime_Avg_Score"] - freight_matrix["Delayed_Avg_Score"]

print("=== FREIGHT COST BURDEN VS. REVIEW SCORE DROP ===")
print(freight_matrix.round(2))

# %% [Cell 4]: Product Category Friction & Export Clean Data for Power BI
import os
import pandas as pd

# 1. Load products, English category translations, and order items
products = pd.read_csv("../data/raw/olist_products_dataset.csv")
translations = pd.read_csv("../data/raw/product_category_name_translation.csv")
items = pd.read_csv("../data/raw/olist_order_items_dataset.csv")

# 2. Keep 1 primary product per order (prevents multi-item orders from duplicating rows)
first_item = items[["order_id", "product_id"]].drop_duplicates(subset=["order_id"])

# 3. Join Portuguese category names, then join English translations
order_cat = (
    first_item
    .merge(products[["product_id", "product_category_name"]], on="product_id", how="left")
    .merge(translations, on="product_category_name", how="left")
)
order_cat["category"] = order_cat["product_category_name_english"].fillna("other_uncategorized")

# 4. Add the 'category' column into your main DataFrame 'df'
df = df.drop(columns=["category"], errors="ignore").merge(order_cat[["order_id", "category"]], on="order_id", how="left")

# 5. Group by category to find the Top 8 categories with the most delayed orders
cat_summary = (
    df.groupby("category", as_index=False)
    .agg(
        total_orders=("order_id", "count"),
        delayed_orders=("is_delayed", "sum"),
        delay_rate_pct=("is_delayed", lambda x: x.mean() * 100),
        avg_review_score=("review_score", "mean")
    )
    .sort_values("delayed_orders", ascending=False)
    .head(8)
)

print("=== TOP 8 PRODUCT CATEGORIES BY DELAYED ORDER VOLUME ===")
print(cat_summary.round(2).to_string(index=False))

# 6. Export clean 96,470-row table to data/processed/ for Power BI
os.makedirs("../data/processed", exist_ok=True)
df.to_csv("../data/processed/olist_clean_orders.csv", index=False)

print(f"\nSuccess! Exported {len(df):,} clean orders for Power BI.")