import os
import json
import duckdb
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
CLEAN_DIR = os.path.join(BASE_DIR, "data", "clean")
os.makedirs(CLEAN_DIR, exist_ok=True)
DB_PATH = os.path.join(BASE_DIR, "data", "zippto.duckdb")

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

con = duckdb.connect(DB_PATH)

with open(os.path.join(RAW_DIR, "cost_sheet.json")) as f:
    cost_sheet = json.load(f)

gross_margin = cost_sheet["gross_margin_on_goods"]
packaging_cost = cost_sheet["packaging_cost_per_order"]
night_store_cost = cost_sheet["night_store_cost_per_store_per_night_inr"]

# 1. Load raw tables
con.execute(f"""
CREATE TABLE raw_orders AS
SELECT * FROM read_csv_auto('{RAW_DIR.replace(chr(92), '/')}/orders.csv', sample_size=-1);

CREATE TABLE customers AS
SELECT * FROM read_csv_auto('{RAW_DIR.replace(chr(92), '/')}/customers.csv');

CREATE TABLE stores AS
SELECT * FROM read_csv_auto('{RAW_DIR.replace(chr(92), '/')}/stores.csv');

CREATE TABLE riders AS
SELECT * FROM read_csv_auto('{RAW_DIR.replace(chr(92), '/')}/riders.csv');

CREATE TABLE experiment_assignment AS
SELECT * FROM read_csv_auto('{RAW_DIR.replace(chr(92), '/')}/experiment_assignment.csv');

CREATE TABLE cost_rider_by_hour AS
SELECT * FROM read_csv_auto('{RAW_DIR.replace(chr(92), '/')}/cost_rider_by_hour.csv');
""")

# 2. Check rider-city / customer-city mismatches & other subtle checks
print("=== ADDITIONAL DATA INTEGRITY CHECKS ===")
print("Rider city != Store city:", con.execute(f"""
    SELECT COUNT(*) FROM raw_orders o
    JOIN riders r ON o.rider_id = r.rider_id
    JOIN stores s ON o.store_id = s.store_id
    WHERE r.city != s.city
""").fetchone()[0])

print("Customer city != Store city:", con.execute(f"""
    SELECT COUNT(*) FROM raw_orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN stores s ON o.store_id = s.store_id
    WHERE c.city != s.city
""").fetchone()[0])

print("Non-test delivered with discount > gmv:", con.execute(f"""
    SELECT COUNT(*) FROM raw_orders
    WHERE is_test = FALSE AND status = 'DELIVERED' AND discount > gmv
""").fetchone()[0])

print("Raw orders with NULL promo_code vs non-zero discount:", con.execute(f"""
    SELECT COUNT(*) FROM raw_orders WHERE promo_code IS NULL AND discount > 0
""").fetchone()[0])

print("Raw orders with non-NULL promo_code vs zero discount:", con.execute(f"""
    SELECT COUNT(*) FROM raw_orders WHERE promo_code IS NOT NULL AND discount = 0
""").fetchone()[0])

print("Any duplicate order_id where is_test differs:", con.execute(f"""
    SELECT COUNT(*) FROM (
        SELECT order_id, COUNT(DISTINCT is_test) AS d FROM raw_orders GROUP BY 1 HAVING d > 1
    )
""").fetchone()[0])

print("Night orders by delivery_fee & experiment_group (since launch, dedup, non-test, delivered):")
# Build clean staging tables in SQL
con.execute(f"""
-- Step 1: Normalize timestamps to IST and city names, preserve row_num for deterministic dedup
-- Prefer 'app' row over 'legacy_pos' when duplicates exist (same underlying timestamp after UTC->IST!)
CREATE TABLE orders_normalized AS
SELECT
    order_id,
    CASE WHEN status = 'REFUNDED' THEN REGEXP_REPLACE(order_id, '-R$', '') ELSE order_id END AS base_order_id,
    customer_id,
    store_id,
    rider_id,
    city AS raw_city,
    CASE LOWER(TRIM(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr' THEN 'Bengaluru'
        WHEN 'mumbai' THEN 'Mumbai'
        WHEN 'bombay' THEN 'Mumbai'
        WHEN 'gurugram' THEN 'Gurugram'
        WHEN 'gurgaon' THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd' THEN 'Hyderabad'
        ELSE TRIM(city)
    END AS city,
    created_at AS raw_created_at,
    source_system,
    CASE
        WHEN source_system = 'legacy_pos' THEN
            (TRY_CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'UTC') + INTERVAL 5 HOURS + INTERVAL 30 MINUTES
        ELSE
            TRY_CAST(created_at AS TIMESTAMP)
    END AS created_at_ist,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes,
    is_test
FROM raw_orders;

-- Step 2: Deduplicate on order_id (keep 'app' over 'legacy_pos', canonical city string if tied)
CREATE TABLE orders_dedup AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                CASE WHEN raw_city IN ('Bengaluru','Mumbai','Gurugram','Hyderabad') THEN 0 ELSE 1 END,
                created_at_ist
        ) AS rn
    FROM orders_normalized
)
WHERE rn = 1;

-- Step 3: Remove test orders (is_test = TRUE / customer_id = 'C_TEST_QA' / order_id LIKE 'T%')
CREATE TABLE orders_valid AS
SELECT *
FROM orders_dedup
WHERE is_test = FALSE
  AND customer_id != 'C_TEST_QA'
  AND NOT STARTS_WITH(order_id, 'T');

-- Step 4: Separate refund rows (linked to original order via base_order_id)
CREATE TABLE refunds_clean AS
SELECT
    r.order_id AS refund_id,
    r.base_order_id AS order_id,
    ABS(r.gmv) AS refund_gmv,
    r.gmv AS refund_gmv_signed,
    r.created_at_ist AS refund_at_ist
FROM orders_valid r
WHERE r.status = 'REFUNDED';

-- Step 5: Master delivered orders fact table with dimensions, refund, cost & margin columns
CREATE TABLE fact_orders AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    s.night_enabled,
    c.signup_date,
    e.experiment_group,
    e.assigned_at,
    o.created_at_ist,
    CAST(o.created_at_ist AS DATE) AS order_date_ist,
    EXTRACT(HOUR FROM o.created_at_ist)::INT AS hour_ist,
    EXTRACT(DOW FROM o.created_at_ist)::INT AS dow_ist,
    CASE WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS day_part,
    CASE
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN '00-04 (Night)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 6 AND 11 THEN '06-12 (Morning)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 12 AND 17 THEN '12-18 (Afternoon)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 18 AND 21 THEN '18-22 (Evening)'
        ELSE '22-24 (Late Eve)'
    END AS hour_band,
    (DATEDIFF('day', DATE '2026-08-03', CAST(o.created_at_ist AS DATE)) // 7 + 1)::INT AS week_num,
    CASE WHEN o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' THEN TRUE ELSE FALSE END AS since_launch,
    (DATEDIFF('day', DATE '2026-09-28', CAST(o.created_at_ist AS DATE)) // 7 + 1)::INT AS post_launch_week,
    o.source_system,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    (o.delivered_minutes <= o.promised_minutes) AS is_on_time,
    COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
    (r.order_id IS NOT NULL) AS is_refunded,
    r.refund_at_ist,
    (o.gmv - COALESCE(r.refund_gmv, 0.0)) AS net_gmv,
    -- Unit economics per cost_sheet.json:
    -- Net revenue = 22% * (GMV - discount) + delivery_fee
    ({gross_margin} * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
    cr.rider_cost_per_order AS rider_cost,
    {packaging_cost} AS packaging_cost
FROM orders_valid o
LEFT JOIN refunds_clean r ON o.order_id = r.order_id
LEFT JOIN stores s ON o.store_id = s.store_id
LEFT JOIN customers c ON o.customer_id = c.customer_id
LEFT JOIN experiment_assignment e ON o.customer_id = e.customer_id
LEFT JOIN cost_rider_by_hour cr ON EXTRACT(HOUR FROM o.created_at_ist)::INT = cr.hour
WHERE o.status = 'DELIVERED';

-- Step 6: Store-night spine (all 16 night-enabled stores x 56 dates since launch = 896 store-nights)
CREATE TABLE store_nights AS
WITH dates AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS t(d)
),
night_stores AS (
    SELECT store_id, city FROM stores WHERE night_enabled = TRUE
),
agg AS (
    SELECT
        store_id,
        order_date_ist AS night_date,
        COUNT(*) AS night_orders
    FROM fact_orders
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY 1, 2
)
SELECT
    ns.store_id,
    ns.city,
    d.night_date,
    COALESCE(a.night_orders, 0) AS night_orders,
    {night_store_cost} AS store_night_cost,
    CASE WHEN COALESCE(a.night_orders, 0) > 0 THEN {night_store_cost} / a.night_orders ELSE NULL END AS cost_per_order
FROM night_stores ns
CROSS JOIN dates d
LEFT JOIN agg a ON ns.store_id = a.store_id AND d.night_date = a.night_date;

-- Step 7: Enrich fact_orders with allocated night store cost and contribution margin
CREATE TABLE fact_orders_enriched AS
SELECT
    f.*,
    CASE
        WHEN f.since_launch = TRUE AND f.day_part = 'Night' THEN sn.cost_per_order
        ELSE 0.0
    END AS night_store_cost_allocated,
    (f.net_revenue - f.rider_cost - f.packaging_cost -
        CASE WHEN f.since_launch = TRUE AND f.day_part = 'Night' THEN sn.cost_per_order ELSE 0.0 END
    ) AS contribution_margin,
    -- Also compute refund-adjusted contribution margin (sensitivity check: deducting 22% margin lost on refunded GMV, or full refund GMV)
    (f.net_revenue - f.refund_gmv * {gross_margin} - f.rider_cost - f.packaging_cost -
        CASE WHEN f.since_launch = TRUE AND f.day_part = 'Night' THEN sn.cost_per_order ELSE 0.0 END
    ) AS cm_net_of_refund_margin,
    (f.net_revenue - f.refund_gmv - f.rider_cost - f.packaging_cost -
        CASE WHEN f.since_launch = TRUE AND f.day_part = 'Night' THEN sn.cost_per_order ELSE 0.0 END
    ) AS cm_net_of_full_refund
FROM fact_orders f
LEFT JOIN store_nights sn
    ON f.store_id = sn.store_id AND f.order_date_ist = sn.night_date;
""")

print(con.execute(f"""
    SELECT experiment_group, day_part, delivery_fee, COUNT(*) AS orders
    FROM fact_orders_enriched
    WHERE since_launch = TRUE
    GROUP BY 1, 2, 3
    ORDER BY 2, 1, 3
""").df().to_string(index=False))

print("\n=== CHECK CANCELLED ORDERS SUMMARY ===")
print(con.execute(f"""
    SELECT
        CASE WHEN created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' THEN 'Post-launch' ELSE 'Pre-launch' END AS period,
        CASE WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS day_part,
        COUNT(*) AS cancelled_orders
    FROM orders_valid
    WHERE status = 'CANCELLED'
    GROUP BY 1, 2
    ORDER BY 1, 2
""").df().to_string(index=False))

print("\n=== CHECK EXACT DATE BOUNDARY NULLS ===")
print("NULL created_at_ist:", con.execute("SELECT COUNT(*) FROM orders_normalized WHERE created_at_ist IS NULL").fetchone()[0])
print("Check if raw_orders deduplication affects legacy_pos vs app night count:")
print("Before dedup, raw_orders UTC count:", con.execute("SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos'").fetchone()[0])
print("Clean fact_orders total:", con.execute("SELECT COUNT(*) FROM fact_orders_enriched").fetchone()[0])
print("Clean fact_orders since_launch:", con.execute("SELECT COUNT(*) FROM fact_orders_enriched WHERE since_launch").fetchone()[0])
print("Clean store_nights total:", con.execute("SELECT COUNT(*) FROM store_nights").fetchone()[0])
print("Clean store_nights zero-order:", con.execute("SELECT COUNT(*) FROM store_nights WHERE night_orders = 0").fetchone()[0])
print("Total night store cost:", con.execute("SELECT SUM(store_night_cost) FROM store_nights").fetchone()[0])

print("\n=== CHECK DATA CLEANING WATERFALL (EXACT ROW COUNTS) ===")
waterfall = con.execute(f"""
SELECT '1. Raw orders.csv' AS step, COUNT(*) AS rows FROM raw_orders
UNION ALL SELECT '2. After deduplication (on order_id)', COUNT(*) FROM orders_dedup
UNION ALL SELECT '3. After removing test orders (is_test/C_TEST_QA/T*)', COUNT(*) FROM orders_valid
UNION ALL SELECT '4. After separating refund rows (status=REFUNDED)', COUNT(*) FROM orders_valid WHERE status != 'REFUNDED'
UNION ALL SELECT '5. After excluding cancelled (DELIVERED only)', COUNT(*) FROM fact_orders_enriched
""").df()
print(waterfall.to_string(index=False))

# Check if any refund rows exist before/after launch and matched properly
print("\n=== CHECK PROMO CODES IN DELIVERED ORDERS (SINCE LAUNCH) ===")
print(con.execute(f"""
    SELECT day_part, COALESCE(promo_code, 'NONE') AS promo, COUNT(*) AS orders,
           ROUND(AVG(gmv), 2) AS avg_gmv, ROUND(AVG(discount), 2) AS avg_disc,
           ROUND(AVG(discount / gmv) * 100, 2) AS disc_pct
    FROM fact_orders_enriched
    WHERE since_launch = TRUE
    GROUP BY 1, 2 ORDER BY 1, 2
""").df().to_string(index=False))

print("\n=== CHECK RIDER/CITY COST & DELIVERED MINUTES BY HOUR ===")
print(con.execute(f"""
    SELECT hour_ist, COUNT(*) AS orders, ROUND(AVG(rider_cost), 2) AS rider_cost,
           ROUND(AVG(delivered_minutes), 2) AS avg_deliv_min,
           ROUND(AVG(promised_minutes), 2) AS avg_prom_min,
           ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1 ELSE 0 END), 2) AS on_time_pct
    FROM fact_orders_enriched
    WHERE since_launch = TRUE
    GROUP BY 1 ORDER BY 1
""").df().to_string(index=False))

con.close()
print("\nDuckDB built successfully at:", DB_PATH)
