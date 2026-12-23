import os
import duckdb
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "zippto.duckdb")
OUT_DIR = os.path.join(BASE_DIR, "data", "clean")
con = duckdb.connect(DB_PATH, read_only=True)

# 1. Store-level summary (for dashboard drill-down & report)
store_summary = con.execute("""
SELECT
    s.store_id,
    s.city,
    s.night_enabled,
    COUNT(CASE WHEN f.since_launch AND f.day_part = 'Night' THEN 1 END) AS night_orders,
    COUNT(CASE WHEN f.since_launch AND f.day_part = 'Night' AND f.experiment_group = 'control' THEN 1 END) AS night_ctrl_orders,
    COUNT(CASE WHEN f.since_launch AND f.day_part = 'Night' AND f.experiment_group = 'free_delivery' THEN 1 END) AS night_trt_orders,
    ROUND(COUNT(CASE WHEN f.since_launch AND f.day_part = 'Night' THEN 1 END) / 56.0, 2) AS avg_orders_per_night,
    ROUND(AVG(CASE WHEN f.since_launch AND f.day_part = 'Night' THEN f.contribution_margin END), 2) AS night_cm_per_order,
    ROUND(AVG(CASE WHEN f.since_launch AND f.day_part = 'Night' AND f.experiment_group = 'control' THEN f.contribution_margin END), 2) AS ctrl_night_cm_per_order,
    ROUND(AVG(CASE WHEN f.since_launch AND f.day_part = 'Night' AND f.experiment_group = 'free_delivery' THEN f.contribution_margin END), 2) AS trt_night_cm_per_order,
    ROUND(SUM(CASE WHEN f.since_launch AND f.day_part = 'Night' THEN f.contribution_margin ELSE 0 END), 2) AS total_night_cm,
    ROUND(100.0 * AVG(CASE WHEN f.since_launch AND f.day_part = 'Night' THEN CASE WHEN f.is_on_time THEN 1.0 ELSE 0.0 END END), 2) AS night_on_time_pct,
    COUNT(CASE WHEN f.since_launch AND f.day_part = 'Day' THEN 1 END) AS day_orders,
    ROUND(AVG(CASE WHEN f.since_launch AND f.day_part = 'Day' THEN f.contribution_margin END), 2) AS day_cm_per_order
FROM stores s
LEFT JOIN fact_orders_enriched f ON s.store_id = f.store_id
GROUP BY s.store_id, s.city, s.night_enabled
ORDER BY s.city, s.store_id
""").df()
store_summary.to_csv(os.path.join(OUT_DIR, "store_summary.csv"), index=False)

# 2. Data quality cleaning waterfall + issue table
wf = pd.DataFrame([
    {"step": "1. Raw orders.csv", "rows": 340249, "removed": 0, "reason": "All ingested records (16 weeks: Aug 3 – Nov 22, 2026)"},
    {"step": "2. Deduplicated on order_id", "rows": 336547, "removed": 3702, "reason": "Removed duplicate order_id rows (1,133 exact; 2,569 cross-system/city variants)"},
    {"step": "3. Excluded QA / test orders", "rows": 335647, "removed": 900, "reason": "Removed is_test=TRUE / C_TEST_QA / T* (917 raw, 17 already deduped)"},
    {"step": "4. Separated refund rows", "rows": 325642, "removed": 10005, "reason": "Joined status=REFUNDED (-R suffix, neg GMV, +6h timestamp) to original order"},
    {"step": "5. Delivered orders only", "rows": 316981, "removed": 8661, "reason": "Excluded status=CANCELLED (8,793 raw; 102 deduped; 30 test)"},
])
wf.to_csv(os.path.join(OUT_DIR, "cleaning_waterfall.csv"), index=False)

# 3. Hourly breakdown (since launch)
hourly = con.execute("""
SELECT
    hour_ist,
    day_part,
    hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov,
    ROUND(AVG(discount), 2) AS avg_disc,
    ROUND(AVG(delivery_fee), 2) AS avg_fee,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost), 2) AS rider_cost,
    ROUND(AVG(packaging_cost), 2) AS packaging_cost,
    ROUND(AVG(night_store_cost_allocated), 2) AS night_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY 1, 2, 3
ORDER BY 1
""").df()
hourly.to_csv(os.path.join(OUT_DIR, "hourly_since_launch.csv"), index=False)

# 4. City x Experiment Group summary (user-level denominators!)
city_exp = con.execute("""
WITH assigned AS (
    SELECT e.customer_id, e.experiment_group, c.city
    FROM experiment_assignment e
    JOIN customers c ON e.customer_id = c.customer_id
),
night_u AS (
    SELECT customer_id, COUNT(*) AS night_orders, SUM(gmv) AS night_gmv, SUM(contribution_margin) AS night_cm
    FROM fact_orders_enriched
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY 1
)
SELECT
    a.city,
    a.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(COALESCE(n.night_orders, 0)) AS night_orders,
    ROUND(AVG(COALESCE(n.night_orders, 0)), 4) AS orders_per_user,
    ROUND(AVG(CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN 100.0 ELSE 0.0 END), 2) AS conversion_pct,
    ROUND(SUM(COALESCE(n.night_cm, 0)), 2) AS total_night_cm,
    ROUND(AVG(COALESCE(n.night_cm, 0)), 2) AS cm_per_user
FROM assigned a
LEFT JOIN night_u n ON a.customer_id = n.customer_id
GROUP BY 1, 2
ORDER BY 1, 2
""").df()
city_exp.to_csv(os.path.join(OUT_DIR, "experiment_city_summary.csv"), index=False)

# 5. Pre-export user counts by city x experiment_group so dashboard denominator is exact
user_counts = con.execute("""
SELECT c.city, e.experiment_group, COUNT(*) AS assigned_users
FROM experiment_assignment e
JOIN customers c ON e.customer_id = c.customer_id
GROUP BY 1, 2 ORDER BY 1, 2
""").df()
user_counts.to_csv(os.path.join(OUT_DIR, "assigned_user_counts.csv"), index=False)

# 6. Pre-export post-launch day/night by week and experiment_group (exact weekly night volume)
wk_exp = con.execute("""
SELECT post_launch_week, experiment_group, day_part,
       COUNT(*) AS orders, SUM(gmv) AS gmv, SUM(net_gmv) AS net_gmv,
       SUM(contribution_margin) AS total_cm, AVG(contribution_margin) AS cm_per_order
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
""").df()
wk_exp.to_csv(os.path.join(OUT_DIR, "weekly_by_group.csv"), index=False)

con.close()
print("All auxiliary clean CSVs exported successfully!")
print(store_summary[["store_id","city","night_enabled","orders_per_night" if "orders_per_night" in store_summary else "avg_orders_per_night","ctrl_night_cm_per_order","night_cm_per_order"]].head(8).to_string(index=False))
