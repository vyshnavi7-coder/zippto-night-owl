-- =============================================================================
-- Zippto Night Owl: End-to-End SQL Pipeline & 12 Business Questions (DuckDB SQL)
-- Dataset: zippto_night_owl_v1.1 (16 weeks: 2026-08-03 to 2026-11-22 IST)
-- Night launch: 2026-09-28 00:00:00 IST (Week 9)
-- Night window: 00:00:00 to 03:59:59 IST (hour 0, 1, 2, 3)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- PART A: DATA CLEANING & MODELING PIPELINE
-- -----------------------------------------------------------------------------

-- 1. Load raw tables (update path if running from a different directory)
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv_auto('data/raw/orders.csv', sample_size=-1);

CREATE OR REPLACE TABLE customers AS
SELECT * FROM read_csv_auto('data/raw/customers.csv');

CREATE OR REPLACE TABLE stores AS
SELECT * FROM read_csv_auto('data/raw/stores.csv');

CREATE OR REPLACE TABLE riders AS
SELECT * FROM read_csv_auto('data/raw/riders.csv');

CREATE OR REPLACE TABLE experiment_assignment AS
SELECT * FROM read_csv_auto('data/raw/experiment_assignment.csv');

CREATE OR REPLACE TABLE cost_rider_by_hour AS
SELECT * FROM read_csv_auto('data/raw/cost_rider_by_hour.csv');

-- 2. Normalize timestamps (UTC -> IST for legacy_pos) & canonical city names
--    Raw city has 13 dirty variants; legacy_pos uses UTC ISO-8601 ('...Z').
--    Refund rows use '-R' suffix on order_id; strip to link to original order.
CREATE OR REPLACE TABLE orders_normalized AS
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
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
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

-- 3. Deduplicate on order_id (catches 3,702 duplicate rows vs only 1,133 exact-row matches!)
--    When an order appears in both app & legacy_pos (1,547 pairs), prefer 'app' and canonical city.
CREATE OR REPLACE TABLE orders_dedup AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                CASE WHEN raw_city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad') THEN 0 ELSE 1 END,
                created_at_ist
        ) AS rn
    FROM orders_normalized
)
WHERE rn = 1;

-- 4. Exclude QA/test orders (917 raw -> 900 deduplicated: is_test = TRUE, C_TEST_QA, T*, GMV = Rs 1)
CREATE OR REPLACE TABLE orders_valid AS
SELECT *
FROM orders_dedup
WHERE is_test = FALSE
  AND customer_id != 'C_TEST_QA'
  AND NOT STARTS_WITH(order_id, 'T');

-- 5. Separate negative refund rows (linked to original order via base_order_id).
--    Crucial: Refund timestamps are ALWAYS +6h after the original order timestamp,
--    so night/day attribution MUST come from the joined original order!
CREATE OR REPLACE TABLE refunds_clean AS
SELECT
    order_id AS refund_id,
    base_order_id AS order_id,
    ABS(gmv) AS refund_gmv,
    gmv AS refund_gmv_signed,
    created_at_ist AS refund_at_ist
FROM orders_valid
WHERE status = 'REFUNDED';

-- 6. Build delivered orders fact table with cost sheet economics
CREATE OR REPLACE TABLE fact_orders AS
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
    CASE WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS day_part,
    CASE
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3   THEN '00-04 (Night)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 6 AND 11  THEN '06-12 (Morning)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 12 AND 17 THEN '12-18 (Afternoon)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 18 AND 21 THEN '18-22 (Evening)'
        ELSE '22-24 (Late Eve)'
    END AS hour_band,
    (DATEDIFF('day', DATE '2026-08-03', CAST(o.created_at_ist AS DATE)) // 7 + 1)::INT AS week_num,
    (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS since_launch,
    (DATEDIFF('day', DATE '2026-09-28', CAST(o.created_at_ist AS DATE)) // 7 + 1)::INT AS post_launch_week,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    (o.delivered_minutes <= o.promised_minutes) AS is_on_time,
    COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
    (r.order_id IS NOT NULL) AS is_refunded,
    (o.gmv - COALESCE(r.refund_gmv, 0.0)) AS net_gmv,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
    cr.rider_cost_per_order AS rider_cost,
    7.0 AS packaging_cost
FROM orders_valid o
LEFT JOIN refunds_clean r ON o.order_id = r.order_id
LEFT JOIN stores s ON o.store_id = s.store_id
LEFT JOIN customers c ON o.customer_id = c.customer_id
LEFT JOIN experiment_assignment e ON o.customer_id = e.customer_id
LEFT JOIN cost_rider_by_hour cr ON EXTRACT(HOUR FROM o.created_at_ist)::INT = cr.hour
WHERE o.status = 'DELIVERED';

-- 7. Build store-night spine (16 night-enabled stores x 56 nights = 896 store-nights)
--    Includes store-nights with 0 orders if any existed (verified: 0 zero-order store-nights).
CREATE OR REPLACE TABLE store_nights AS
WITH dates AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS t(d)
),
night_stores AS (
    SELECT store_id, city FROM stores WHERE night_enabled = TRUE
),
agg AS (
    SELECT store_id, order_date_ist AS night_date, COUNT(*) AS night_orders
    FROM fact_orders
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY 1, 2
)
SELECT
    ns.store_id,
    ns.city,
    d.night_date,
    COALESCE(a.night_orders, 0) AS night_orders,
    2300.0 AS store_night_cost,
    CASE WHEN COALESCE(a.night_orders, 0) > 0 THEN 2300.0 / a.night_orders ELSE NULL END AS cost_per_order
FROM night_stores ns
CROSS JOIN dates d
LEFT JOIN agg a ON ns.store_id = a.store_id AND d.night_date = a.night_date;

-- 8. Enrich fact_orders with allocated night store cost & contribution margin
CREATE OR REPLACE TABLE fact_orders_enriched AS
SELECT
    f.*,
    CASE WHEN f.since_launch AND f.day_part = 'Night' THEN sn.cost_per_order ELSE 0.0 END AS night_store_cost_allocated,
    (f.net_revenue - f.rider_cost - f.packaging_cost -
        CASE WHEN f.since_launch AND f.day_part = 'Night' THEN sn.cost_per_order ELSE 0.0 END
    ) AS contribution_margin
FROM fact_orders f
LEFT JOIN store_nights sn
    ON f.store_id = sn.store_id AND f.order_date_ist = sn.night_date;


-- -----------------------------------------------------------------------------
-- PART B: THE 12 BUSINESS QUESTIONS
-- -----------------------------------------------------------------------------

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders_all_16_weeks
FROM fact_orders_enriched;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked.
SELECT
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS rank
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY city
ORDER BY rank;

-- Q3: Share of orders since launch that are night orders (%).
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN day_part = 'Night' THEN 1 ELSE 0 END) AS night_orders,
    ROUND(100.0 * AVG(CASE WHEN day_part = 'Night' THEN 1 ELSE 0 END), 2) AS night_share_pct
FROM fact_orders_enriched
WHERE since_launch = TRUE;

-- Q4: Average order value (GMV) of night and day orders since launch.
SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part;

-- Q5: On-time % (delivered <= promised minutes) for night and day since launch.
SELECT
    day_part,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1 ELSE 0 END), 2) AS on_time_pct,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part;

-- Q6: Contribution margin per order for night and day since launch
--     (includes fixed Rs 2,300/store-night across ALL 896 night-enabled store-nights).
SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(packaging_cost), 2) AS avg_packaging_cost,
    ROUND(AVG(night_store_cost_allocated), 2) AS avg_night_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part;

-- Q7: Which city has the most negative contribution margin per night order?
SELECT
    city,
    COUNT(*) AS night_orders,
    ROUND(AVG(net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(night_store_cost_allocated), 2) AS avg_night_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_night_order,
    ROUND(SUM(contribution_margin), 2) AS total_night_cm
FROM fact_orders_enriched
WHERE since_launch = TRUE AND day_part = 'Night'
GROUP BY city
ORDER BY cm_per_night_order ASC;

-- Q8: Night repeat rate (% of night customers placing >= 2 night orders since launch).
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM fact_orders_enriched
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END), 2) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
--     NOTE: Attributed to original order's day_part via base_order_id join!
SELECT
    day_part,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part;

-- Q10: How many duplicate order rows did you remove?
SELECT
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM orders_dedup) AS duplicate_rows_removed;

-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE source_system = 'legacy_pos';

-- Q12: Experiment: night orders per assigned user in free_delivery vs control & % lift.
WITH night_by_user AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM fact_orders_enriched
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY customer_id
),
grp AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(COALESCE(n.night_orders, 0)) AS night_orders,
        AVG(COALESCE(n.night_orders, 0)) AS orders_per_user
    FROM experiment_assignment e
    LEFT JOIN night_by_user n ON e.customer_id = n.customer_id
    GROUP BY e.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(orders_per_user, 4) AS night_orders_per_user,
    ROUND(100.0 * (
        (SELECT orders_per_user FROM grp WHERE experiment_group = 'free_delivery') /
        (SELECT orders_per_user FROM grp WHERE experiment_group = 'control') - 1
    ), 2) AS lift_pct
FROM grp
ORDER BY experiment_group;
