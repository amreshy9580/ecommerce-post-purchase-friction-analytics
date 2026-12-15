# %% [Cell 1]: RCA Setup — Load CSVs & Engineer Operational Failure Flags
import pandas as pd
import numpy as np

# 1. Load core tables from ../data/raw/
orders = pd.read_csv("../data/raw/olist_orders_dataset.csv")
items = pd.read_csv("../data/raw/olist_order_items_dataset.csv")

# 2. Parse timestamps in orders & items
date_cols = [
    "order_purchase_timestamp",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]
for col in date_cols:
    orders[col] = pd.to_datetime(orders[col])

items["shipping_limit_date"] = pd.to_datetime(items["shipping_limit_date"])

# 3. Filter for valid delivered orders with complete carrier & customer timestamps
df = orders[
    (orders["order_status"] == "delivered") &
    (orders["order_delivered_customer_date"].notna()) &
    (orders["order_delivered_carrier_date"].notna())
].copy()

# 4. Aggregate items to 1 row per order (earliest SLA deadline + total price & freight)
item_agg = items.groupby("order_id", as_index=False).agg(
    shipping_limit_date=("shipping_limit_date", "min"),
    total_price=("price", "sum"),
    total_freight=("freight_value", "sum")
)

# 5. Inner-merge 'df' with 'item_agg' on 'order_id'
df = df.merge(item_agg, on="order_id", how="inner")

# 6. Calculate 'dispatch_days' (carrier date minus purchase date)
df["dispatch_days"] = (df["order_delivered_carrier_date"] - df["order_purchase_timestamp"]).dt.days

# 7. Calculate 'transit_days' (customer date minus carrier date)
df["transit_days"] = (df["order_delivered_customer_date"] - df["order_delivered_carrier_date"]).dt.days

# 8. Create binary flag 'is_delayed' (1 if customer date > estimated date, else 0)
df["is_delayed"] = (df["order_delivered_customer_date"] > df["order_estimated_delivery_date"]).astype(int)

# 9. Create binary flag 'is_sla_breach' (1 if carrier date > shipping_limit_date, else 0)
df["is_sla_breach"] = (df["order_delivered_carrier_date"] > df["shipping_limit_date"]).astype(int)

print(f"RCA Dataset Ready: {len(df):,} valid delivered orders")
print(f"Total Delayed Orders     : {df['is_delayed'].sum():,} ({df['is_delayed'].mean()*100:.2f}%)")
print(f"Total Seller SLA Breaches: {df['is_sla_breach'].sum():,} ({df['is_sla_breach'].mean()*100:.2f}%)")

# %% [Cell 2]: Block 2 — Mutually Exclusive Root-Cause Attribution (Pareto Table)

# 1. Load customer and seller tables to identify Intra-State vs. Inter-State routes
customers = pd.read_csv("../data/raw/olist_customers_dataset.csv")
sellers = pd.read_csv("../data/raw/olist_sellers_dataset.csv")

# Map 1 primary seller_state per order so we don't duplicate multi-item rows
order_seller = (
    items[["order_id", "seller_id"]]
    .drop_duplicates(subset=["order_id"])
    .merge(sellers[["seller_id", "seller_state"]], on="seller_id", how="left")
)

# Attach seller_state and customer_state to your existing 'df' from Cell 1
df = (
    df.merge(order_seller[["order_id", "seller_state"]], on="order_id", how="left")
      .merge(customers[["customer_id", "customer_state"]], on="customer_id", how="left")
)

# 2. Engineer interstate flag and exact days late
df["is_interstate"] = (df["seller_state"] != df["customer_state"]).astype(int)
df["days_late"] = (df["order_delivered_customer_date"] - df["order_estimated_delivery_date"]).dt.days

# 3. Isolate ONLY delayed orders to classify WHY each order failed
delayed_df = df[df["is_delayed"] == 1].copy()

# Classify root causes (works just like SQL's CASE WHEN ... THEN ... ELSE ... END)
conditions = [
    delayed_df["is_sla_breach"] == 1,
    delayed_df["is_interstate"] == 1
]
choices = [
    "1. Seller SLA Breach (Late Dispatch)",
    "2. Inter-State Carrier Transit Delay"
]
delayed_df["root_cause"] = np.select(
    conditions,
    choices,
    default="3. Intra-State / Local Carrier Delay"
)

# 4. Aggregate into a Pareto Summary Table
pareto_df = (
    delayed_df.groupby("root_cause", as_index=False)
    .agg(
        delayed_orders=("order_id", "count"),
        avg_dispatch_days=("dispatch_days", "mean"),
        avg_transit_days=("transit_days", "mean"),
        avg_days_late=("days_late", "mean")
    )
    .sort_values("delayed_orders", ascending=False)
)

pareto_df["share_of_delays_pct"] = (pareto_df["delayed_orders"] / len(delayed_df)) * 100
pareto_df["cumulative_pct"] = pareto_df["share_of_delays_pct"].cumsum()

print("=== BLOCK 2: PARETO ROOT-CAUSE ATTRIBUTION (ALL DELAYED ORDERS) ===")
print(pareto_df.round(2).to_string(index=False))

# %% [Cell 3]: Block 3 — Geographic Corridor & Package Weight Drill-Down

# 1. Load products table and aggregate total package weight per order (1 row per order)
products = pd.read_csv("../data/raw/olist_products_dataset.csv")

order_weight = (
    items[["order_id", "product_id"]]
    .merge(products[["product_id", "product_weight_g"]], on="product_id", how="left")
    .groupby("order_id", as_index=False)["product_weight_g"]
    .sum()
)

# Attach weight to 'df' safely (drops column first in case you re-run this cell)
df = df.drop(columns=["product_weight_g"], errors="ignore").merge(order_weight, on="order_id", how="left")

# 2. Part A: Top 8 Shipping Corridors by Total Delayed Order Volume (min 500 orders)
df["corridor"] = df["seller_state"] + " -> " + df["customer_state"]

corridor_rca = (
    df.groupby("corridor", as_index=False)
    .agg(
        total_orders=("order_id", "count"),
        delayed_orders=("is_delayed", "sum"),
        delay_rate_pct=("is_delayed", lambda x: x.mean() * 100),
        sla_breach_pct=("is_sla_breach", lambda x: x.mean() * 100),
        avg_dispatch_days=("dispatch_days", "mean"),
        avg_transit_days=("transit_days", "mean")
    )
    .query("total_orders >= 500")
    .sort_values("delayed_orders", ascending=False)
    .head(8)
)

print("=== BLOCK 3A: TOP 8 SHIPPING CORRIDORS BY DELAYED ORDER VOLUME ===")
print(corridor_rca.round(2).to_string(index=False))
print("\n")

# 3. Part B: Physical Package Weight vs. Carrier Transit Friction
df["weight_kg"] = df["product_weight_g"] / 1000.0
df["weight_tier"] = pd.cut(
    df["weight_kg"],
    bins=[-0.01, 1, 5, 15, np.inf],
    labels=["1. Light (<1 kg)", "2. Medium (1-5 kg)", "3. Heavy (5-15 kg)", "4. Bulky (>15 kg)"]
)

weight_rca = (
    df.groupby("weight_tier", observed=False, as_index=False)
    .agg(
        total_orders=("order_id", "count"),
        delay_rate_pct=("is_delayed", lambda x: x.mean() * 100),
        avg_transit_days=("transit_days", "mean"),
        avg_freight=("total_freight", "mean")
    )
)

print("=== BLOCK 3B: PHYSICAL PACKAGE WEIGHT VS. TRANSIT FRICTION ===")
print(weight_rca.round(2).to_string(index=False))

# %% [Cell 4]: Block 4 — Generate 2-Panel RCA Visual Dashboard (Pareto + Corridors)
from pathlib import Path
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["figure.dpi"] = 120

# Automatically resolve docs/figures/ whether Spyder runs from root or notebooks/
cwd = Path.cwd()
project_root = cwd.parent if cwd.name == "notebooks" else cwd
FIG_DIR = project_root / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

fig, axes = plt.subplots(1, 2, figsize=(15, 6))
fig.suptitle("Root Cause Analysis (RCA): E-Commerce Fulfillment Delays", fontsize=14, fontweight="bold")

# --- Panel A: RCA Pareto Chart ---
ax1 = axes[0]
bars = ax1.bar(
    pareto_df["root_cause"],
    pareto_df["delayed_orders"],
    color=["#2b5c8f", "#d95f02", "#7570b3"],
    width=0.52
)
ax1.set_title(f"A. Pareto Breakdown of Delayed Orders (n = {len(delayed_df):,})")
ax1.set_ylabel("Number of Delayed Orders")
plt.setp(ax1.get_xticklabels(), rotation=12, ha="right")

# Annotate exact order counts on top of each bar
for bar in bars:
    height = bar.get_height()
    ax1.text(
        bar.get_x() + bar.get_width() / 2,
        height + (len(delayed_df) * 0.01),
        f"{int(height):,}",
        ha="center",
        va="bottom",
        fontsize=9,
        fontweight="bold"
    )
ax1.set_ylim(0, pareto_df["delayed_orders"].max() * 1.15)

# Secondary axis for Cumulative Share (%)
ax1_twin = ax1.twinx()
ax1_twin.plot(
    pareto_df["root_cause"],
    pareto_df["cumulative_pct"],
    color="#111111",
    marker="o",
    linewidth=2.5,
    label="Cumulative %"
)
ax1_twin.axhline(80, color="#c0392b", linestyle="--", linewidth=1.2, label="80% Pareto Threshold")
ax1_twin.set_ylabel("Cumulative Share of Delays (%)")
ax1_twin.set_ylim(0, 112)
ax1_twin.grid(False)
ax1_twin.legend(loc="center right")

# --- Panel B: Top 8 Corridors by Delayed Order Volume ---
ax2 = axes[1]
sns.barplot(
    data=corridor_rca,
    x="delayed_orders",
    y="corridor",
    color="#c0392b",
    ax=ax2
)
ax2.set_title("B. Top 8 Shipping Corridors by Delayed Order Volume")
ax2.set_xlabel("Total Delayed Orders")
ax2.set_ylabel("Shipping Corridor (Origin -> Destination)")

# Annotate delay rate (%) beside each corridor bar
max_corridor_val = corridor_rca["delayed_orders"].max()
for idx, row in enumerate(corridor_rca.itertuples()):
    ax2.text(
        row.delayed_orders + (max_corridor_val * 0.015),
        idx,
        f"{row.delay_rate_pct:.1f}% late",
        va="center",
        fontsize=9,
        fontweight="bold"
    )
ax2.set_xlim(0, max_corridor_val * 1.22)

plt.tight_layout(rect=[0, 0.03, 1, 0.93])
chart_path = FIG_DIR / "05_rca_pareto_analysis.png"
plt.savefig(chart_path, dpi=300)
plt.show()

print(f"RCA Dashboard Chart saved successfully to: {chart_path}")

