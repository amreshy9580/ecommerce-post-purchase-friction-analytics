# -*- coding: utf-8 -*-
"""
Created on Wed Nov 25 18:42:13 2026

@author: DELL
"""

# %% [Cell 1]: Database Connection & Analytical Dataset Extraction
import pandas as pd
import numpy as np
from scipy import stats
from sqlalchemy import create_engine

# Update with your MySQL password
DB_USER = "root"
DB_PASSWORD = "DB_PASSWORD"  # <-- ENTER YOUR MYSQL PASSWORD HERE
DB_HOST = "localhost"
DB_PORT = "3306"
DB_NAME = "ecommerce_friction"

engine = create_engine(f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4")

# Extract order-level analytical table directly from MySQL
query = """
WITH order_sla AS (
    SELECT 
        order_id,
        MIN(shipping_limit_date) AS shipping_limit_date
    FROM olist_order_items
    GROUP BY order_id
),
order_reviews_agg AS (
    SELECT 
        order_id,
        AVG(review_score) AS review_score
    FROM olist_order_reviews
    GROUP BY order_id
),
customer_orders AS (
    SELECT 
        o.order_id,
        c.customer_unique_id,
        o.order_purchase_timestamp,
        o.order_delivered_carrier_date,
        o.order_delivered_customer_date,
        o.order_estimated_delivery_date,
        ROW_NUMBER() OVER(PARTITION BY c.customer_unique_id ORDER BY o.order_purchase_timestamp ASC) AS order_seq,
        COUNT(o.order_id) OVER(PARTITION BY c.customer_unique_id) AS total_customer_orders
    FROM olist_orders o
    JOIN olist_customers c ON o.customer_id = c.customer_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_delivered_carrier_date IS NOT NULL
)
SELECT 
    co.*,
    s.shipping_limit_date,
    r.review_score,
    CASE WHEN co.order_delivered_customer_date > co.order_estimated_delivery_date THEN 1 ELSE 0 END AS is_delayed,
    CASE WHEN co.order_delivered_carrier_date > s.shipping_limit_date THEN 1 ELSE 0 END AS is_sla_breach,
    CASE WHEN co.total_customer_orders > 1 THEN 1 ELSE 0 END AS is_repeat_buyer
FROM customer_orders co
JOIN order_sla s ON co.order_id = s.order_id
LEFT JOIN order_reviews_agg r ON co.order_id = r.order_id;
"""

df = pd.read_sql(query, engine)
print(f"Loaded {len(df):,} analytical order records from MySQL.\n")


# %% [Cell 2]: Hypothesis 1 — Delivery Delay vs. Review Score (Welch's T-Test & Mann-Whitney U)
df_rev = df.dropna(subset=["review_score"])
ontime_scores = df_rev[df_rev["is_delayed"] == 0]["review_score"]
delayed_scores = df_rev[df_rev["is_delayed"] == 1]["review_score"]

t_stat, p_val_t = stats.ttest_ind(ontime_scores, delayed_scores, equal_var=False)
u_stat, p_val_u = stats.mannwhitneyu(ontime_scores, delayed_scores, alternative="two-sided")

print("=== HYPOTHESIS 1: REVIEW SCORE IMPACT ===")
print(f"On-Time Mean Score : {ontime_scores.mean():.3f} (n = {len(ontime_scores):,})")
print(f"Delayed Mean Score : {delayed_scores.mean():.3f} (n = {len(delayed_scores):,})")
print(f"Welch's t-statistic: {t_stat:.2f} | p-value: {p_val_t:.4e}")
print(f"Mann-Whitney U     : {u_stat:.0f} | p-value: {p_val_u:.4e}\n")


# %% [Cell 3]: Hypothesis 2 — First-Order Delay vs. Repeat Purchase Rate (Chi-Square Test)
first_orders = df[df["order_seq"] == 1]
contingency_retention = pd.crosstab(first_orders["is_delayed"], first_orders["is_repeat_buyer"])

chi2_ret, p_val_ret, dof_ret, _ = stats.chi2_contingency(contingency_retention)

# Calculate Odds Ratio
# [[OnTime_Single, OnTime_Repeat], [Delayed_Single, Delayed_Repeat]]
a, b = contingency_retention.loc[0, 0], contingency_retention.loc[0, 1]
c, d = contingency_retention.loc[1, 0], contingency_retention.loc[1, 1]
odds_ratio_ret = (d / c) / (b / a)

print("=== HYPOTHESIS 2: FIRST-ORDER DELAY VS. RETENTION ===")
print(contingency_retention)
print(f"\nChi-Square Statistic: {chi2_ret:.4f} | p-value: {p_val_ret:.6f}")
print(f"Odds Ratio (Delayed vs On-Time Repeat Odds): {odds_ratio_ret:.4f}\n")


# %% [Cell 4]: Hypothesis 3 — Seller SLA Breach vs. Final Delivery Delay (Chi-Square Test)
contingency_sla = pd.crosstab(df["is_sla_breach"], df["is_delayed"])
chi2_sla, p_val_sla, _, _ = stats.chi2_contingency(contingency_sla)

sla_breach_delay_rate = df[df["is_sla_breach"] == 1]["is_delayed"].mean() * 100
sla_met_delay_rate = df[df["is_sla_breach"] == 0]["is_delayed"].mean() * 100

print("=== HYPOTHESIS 3: SELLER SLA BREACH VS. FINAL DELAY ===")
print(f"Delay Rate when Seller Meets SLA   : {sla_met_delay_rate:.2f}%")
print(f"Delay Rate when Seller Breaches SLA: {sla_breach_delay_rate:.2f}%")
print(f"Chi-Square Statistic: {chi2_sla:.2f} | p-value: {p_val_sla:.4e}")