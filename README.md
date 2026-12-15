# E-Commerce Post-Purchase Friction & Customer Retention Analytics

**End-to-End Empirical Investigation Across 96,470 Real-World Orders (MySQL • Python • Applied Statistics • Excel BI)**

![Executive BI Dashboard](docs/figures/06_excel_friction_dashboard.png)

---

## 1. Situation & Business Problem
Digital marketplaces invest heavily in customer acquisition, yet downstream fulfillment failures—missed delivery estimates, delayed seller handoffs, and congested inter-state transit corridors—erode customer satisfaction and repeat purchasing. Analyzing **99,441 historical orders** across **9 relational tables** from the **Olist Brazilian E-Commerce Public Dataset (Sept 2016 – Oct 2018)**, this project quantifies how delivery latency affects customer review scores and repeat-purchase propensity.

---

## 2. Analytical Pipeline (Task & Action)
1. **Relational Data Engineering (`sql/01_schema_setup.sql`, `notebooks/02_db_ingestion.py`):** Designed a 9-table MySQL schema with strict data types (`VARCHAR(32)` MD5 keys, `VARCHAR(10)` postal codes preserving leading zeros, `DECIMAL(10,2)` currency) and reconciled **96,470 valid completed deliveries** (filtering out 8 incomplete ghost deliveries).
2. **SQL Operational & Cohort Analytics (`sql/03_analytics_kpis.sql`):** Engineered CTEs and window functions (`ROW_NUMBER`, `DATEDIFF`, `OVER`) to evaluate delivery promise gaps, seller dispatch SLA breaches, shipping corridors, and customer repeat-purchase cohorts.
3. **Statistical Hypothesis Testing (`notebooks/03_statistical_validation.py`):** Validated observational findings across 96,469 complete-timestamp orders using **Welch’s t-test**, **Mann-Whitney U**, and **Chi-Square ($\chi^2$)** tests with Odds Ratios.
4. **Exploratory Data Analysis & Pareto RCA (`notebooks/04_exploratory_eda.py`, `notebooks/05_root_cause_analysis.py`):** Profiled lead-time skewness, Tukey IQR outliers, shipping cost burden (`freight_value / price`), package weight tiers, and Pareto failure attribution.
5. **Interactive Executive BI Dashboard (`excel/olist_friction_dashboard.xlsx`):** Built a decoupled 3-layer Excel workbook (`Orders_Master_96K`, hidden `Pivot_Engine`, and `Dashboard`) with dynamic KPI cards and cross-filtering state/freight slicers.

---

## 3. Key Empirical Findings (Result)

| Analytical Pillar | Verified Metric | Business Insight |
| :--- | :--- | :--- |
| **Delivery Promise Gap** | **8.11%** delayed (`7,826` orders) vs. **91.89%** on-time (`88,644`) | Delivery duration is right-skewed (**Mean: 12.09 days**, **Median: 10.00 days**, **IQR: 9.00 days**), with **5.21%** extreme outliers exceeding 28.50 days. |
| **Review Sentiment Collapse** | **4.29★** (On-Time) $\rightarrow$ **2.57★** (Delayed) (**-1.72★ drop**) | Statistically significant ($t = 89.40, p < 0.0001$). 1-star reviews jump **7.0x** (**6.60%** $\rightarrow$ **46.16%**), plunging to **1.70★** when >7 days late. |
| **Customer Retention Decay** | **3.05%** $\rightarrow$ **2.49%** repeat rate (**-18.36%** relative drop) | Baseline repeat rate is **3.00%** (`2,801 / 93,350` unique customers). A delayed first order cuts repeat-purchase odds by **17.5%** ($\text{OR} = 0.8254, p = 0.0124$). |
| **Pareto Root-Cause Split** | **83.45%** of delays driven by two root causes | **Inter-state carrier transit delays (56.26%)** and **seller dispatch SLA breaches (27.19%)** explain over four-fifths of all late orders. |
| **Corridor & SLA Multipliers** | **15.49%** delay rate on `SP → RJ`; **3.8x** SLA risk surge | `SP → RJ` suffers **2.5x** the delay rate of local `SP → SP` (`6.22%`) despite similar seller dispatch speeds (~2.8 days). Missing `shipping_limit_date` raises delay risk from **6.49%** to **24.40%** ($\chi^2 = 3409.39, p < 0.0001$). |
| **Shipping Cost Burden** | Uniform **-1.71★ to -1.76★** drop across all freight tiers | Low or free shipping (`<15%` of item price) does not protect against delay dissatisfaction; extreme freight (`>50%`) + delay drops ratings to **2.49★**. |

---

## 4. Actionable Business Recommendations
* **Automated 48-Hour Seller Dispatch SLA Alerts:** Trigger merchant reminders prior to `shipping_limit_date` in high-volume categories (`bed_bath_table`: 811 delays, `health_beauty`: 774 delays, `sports_leisure`: 584 delays) to prevent upstream buffer depletion.
* **Dynamic Inter-State Checkout Buffers:** Recalibrate estimated delivery windows on congested inter-state lanes (`SP → RJ`: 15.49% late, `SP → BA`: 14.95% late, `SP → ES`: 14.17% late) rather than relying on static platform buffers.
* **Future Live Experimentation:** Before rolling out checkout buffer changes platform-wide, run a randomized controlled trial (A/B test) on the `SP → RJ` corridor comparing existing checkout estimates against adjusted delivery buffers + automated seller SLA alerts.

---

## 5. Repository Structure & Reproducibility
* `sql/` — Schema DDL (`01_schema_setup.sql`), cleaning audits (`02_data_cleaning.sql`), and analytical KPIs (`03_analytics_kpis.sql`).
* `notebooks/` — Python scripts (`01`–`05`) for data auditing, database ingestion, statistical hypothesis testing, EDA, and Pareto root-cause analysis.
* `excel/` — Interactive BI workbook (`olist_friction_dashboard.xlsx`) with dynamic KPIs and state/freight slicers.
* `docs/figures/` — High-resolution dashboard, EDA, and Pareto RCA charts.
* `reports/` — Plain-language executive analytics report (`olist_analytics_report.pdf`).
* `powerbi/` — Architecture plan for the upcoming multi-page Power BI `.pbix` dashboard.

### Dataset Source
Download the public [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) from Kaggle and place the 9 CSV files into `data/raw/` before running the SQL ingestion and Python scripts.