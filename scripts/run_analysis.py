import os
import json
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "zippto.duckdb")
OUT_DIR = os.path.join(BASE_DIR, "data", "clean")
os.makedirs(OUT_DIR, exist_ok=True)

con = duckdb.connect(DB_PATH, read_only=True)

print("=================================================================")
print("           M3: THE 12 BUSINESS QUESTIONS (ANSWERS)               ")
print("=================================================================")

# Q1
q1 = con.execute("SELECT COUNT(*) FROM fact_orders_enriched").fetchone()[0]
print(f"Q1  Delivered orders (all 16 weeks, cleaned): {q1:,}")

# Q2
q2 = con.execute("""
SELECT
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY city
ORDER BY city_rank
""").df()
print("\nQ2  Net GMV by city since launch (ranked):")
print(q2.to_string(index=False))

# Q3
q3 = con.execute("""
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN day_part = 'Night' THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN day_part = 'Day' THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * AVG(CASE WHEN day_part = 'Night' THEN 1 ELSE 0 END), 4) AS night_share_pct
FROM fact_orders_enriched
WHERE since_launch = TRUE
""").df()
print("\nQ3  Share of orders since launch that are night orders:")
print(q3.to_string(index=False))

# Q4
q4 = con.execute("""
SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv,
    ROUND(AVG(net_gmv), 2) AS aov_net_gmv,
    ROUND(AVG(discount), 2) AS avg_discount,
    ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part
""").df()
print("\nQ4  Average order value (GMV) since launch:")
print(q4.to_string(index=False))

# Q5
q5 = con.execute("""
SELECT
    day_part,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1 ELSE 0 END), 4) AS on_time_pct,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part
""").df()
print("\nQ5  On-time % since launch:")
print(q5.to_string(index=False))

# Q6
q6 = con.execute("""
SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(discount), 2) AS avg_discount,
    ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee,
    ROUND(AVG(net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(packaging_cost), 2) AS avg_packaging_cost,
    ROUND(AVG(night_store_cost_allocated), 2) AS avg_night_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm,
    ROUND(AVG(cm_net_of_refund_margin), 2) AS cm_per_order_refund_adj,
    ROUND(AVG(cm_net_of_full_refund), 2) AS cm_per_order_full_refund_adj
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part
""").df()
print("\nQ6  Contribution margin per order since launch (cost_sheet.json formula + refund sensitivities):")
print(q6.to_string(index=False))

# Double-check Q6 with direct store_night total cost
sn_total = con.execute("SELECT SUM(store_night_cost) FROM store_nights").fetchone()[0]
night_cnt = con.execute("SELECT COUNT(*) FROM fact_orders_enriched WHERE since_launch = TRUE AND day_part = 'Night'").fetchone()[0]
alloc_total = con.execute("SELECT SUM(night_store_cost_allocated) FROM fact_orders_enriched WHERE since_launch = TRUE AND day_part = 'Night'").fetchone()[0]
print(f"    Store-night cost reconciliation: total={sn_total:,.2f}, allocated={alloc_total:,.2f}, per_order={sn_total/night_cnt:.4f}")

# Q7
q7 = con.execute("""
SELECT
    city,
    COUNT(*) AS night_orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(discount), 2) AS avg_disc,
    ROUND(AVG(delivery_fee), 2) AS avg_fee,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost), 2) AS avg_rider,
    ROUND(AVG(packaging_cost), 2) AS avg_pkg,
    ROUND(AVG(night_store_cost_allocated), 2) AS avg_store_night,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm,
    ROUND(AVG(cm_net_of_refund_margin), 2) AS cm_refund_margin_adj
FROM fact_orders_enriched
WHERE since_launch = TRUE AND day_part = 'Night'
GROUP BY city
ORDER BY cm_per_order ASC
""").df()
print("\nQ7  Night contribution margin by city since launch (most negative first):")
print(q7.to_string(index=False))

# Q8
q8 = con.execute("""
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM fact_orders_enriched
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END), 4) AS repeat_rate_pct,
    ROUND(AVG(night_orders), 4) AS avg_orders_per_buyer
FROM cust_night
""").df()
print("\nQ8  Night repeat rate since launch:")
print(q8.to_string(index=False))

# Q9
q9 = con.execute("""
SELECT
    day_part,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_refunded THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(100.0 * AVG(CASE WHEN is_refunded THEN 1 ELSE 0 END), 4) AS refunded_order_rate_pct,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(SUM(refund_gmv), 2) AS total_refund_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 4) AS refund_rate_gmv_pct
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part
""").df()
print("\nQ9  Refund rate (refunded GMV % of GMV) since launch:")
print(q9.to_string(index=False))

# Also show naive refund rate using refund row's own timestamp (to quantify the +6h trap!)
q9_naive = con.execute("""
SELECT
    CASE WHEN EXTRACT(HOUR FROM r.refund_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS naive_day_part,
    ROUND(SUM(r.refund_gmv), 2) AS naive_refund_gmv
FROM refunds_clean r
JOIN fact_orders_enriched f ON r.order_id = f.order_id
WHERE f.since_launch = TRUE
GROUP BY 1 ORDER BY 1
""").df()
print("    (Trap comparison - if refund rows used their OWN +6h timestamp):")
print(q9_naive.to_string(index=False))

# Q10
q10 = con.execute("""
SELECT
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM orders_dedup) AS dup_rows_removed_total,
    (SELECT COUNT(*) FROM raw_orders) AS raw_rows,
    (SELECT COUNT(*) FROM orders_dedup) AS dedup_rows
""").df()
print("\nQ10 Duplicate order rows removed (on order_id):")
print(q10.to_string(index=False))

# Q11
q11 = con.execute("""
SELECT
    source_system,
    COUNT(*) AS raw_rows
FROM raw_orders
GROUP BY source_system
""").df()
print("\nQ11 Raw rows stamped in UTC:")
print(q11.to_string(index=False))

# Q12
q12 = con.execute("""
WITH assigned AS (
    SELECT customer_id, experiment_group
    FROM experiment_assignment
),
night_by_user AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS night_gmv,
        SUM(contribution_margin) AS night_cm
    FROM fact_orders_enriched
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY customer_id
)
SELECT
    a.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(COALESCE(n.night_orders, 0)) AS total_night_orders,
    ROUND(AVG(COALESCE(n.night_orders, 0)), 6) AS night_orders_per_user,
    ROUND(AVG(CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN 1.0 ELSE 0.0 END) * 100, 4) AS night_conversion_pct,
    ROUND(AVG(COALESCE(n.night_cm, 0)), 4) AS night_cm_per_user
FROM assigned a
LEFT JOIN night_by_user n ON a.customer_id = n.customer_id
GROUP BY a.experiment_group
ORDER BY a.experiment_group
""").df()
ctrl_rate = q12.loc[q12["experiment_group"]=="control", "night_orders_per_user"].values[0]
trt_rate = q12.loc[q12["experiment_group"]=="free_delivery", "night_orders_per_user"].values[0]
print("\nQ12 Experiment - night orders per assigned user since launch:")
print(q12.to_string(index=False))
print(f"    % lift = {((trt_rate - ctrl_rate) / ctrl_rate) * 100:.4f}%  (abs diff = {trt_rate - ctrl_rate:.6f})")

print("\n=================================================================")
print("                 M2: UNIT ECONOMICS BY HOUR BAND                 ")
print("=================================================================")
ue_hb = con.execute("""
SELECT
    hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(discount), 2) AS avg_disc,
    ROUND(AVG(delivery_fee), 2) AS avg_fee,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost), 2) AS avg_rider,
    ROUND(AVG(packaging_cost), 2) AS avg_pkg,
    ROUND(AVG(night_store_cost_allocated), 2) AS avg_store_night,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1 ELSE 0 END), 2) AS on_time_pct,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_pct
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band
""").df()
print(ue_hb.to_string(index=False))

print("\n--- Unit Economics: City x Day Part (Since Launch) ---")
ue_city_dp = con.execute("""
SELECT
    city,
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost + packaging_cost + night_store_cost_allocated), 2) AS avg_total_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm
FROM fact_orders_enriched
WHERE since_launch = TRUE
GROUP BY city, day_part
ORDER BY city, day_part
""").df()
print(ue_city_dp.to_string(index=False))

print("\n--- Unit Economics: Night Orders by City x Experiment Group ---")
ue_city_exp = con.execute("""
SELECT
    city,
    experiment_group,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(discount), 2) AS avg_disc,
    ROUND(AVG(delivery_fee), 2) AS avg_fee,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(night_store_cost_allocated), 2) AS avg_store_night,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm
FROM fact_orders_enriched
WHERE since_launch = TRUE AND day_part = 'Night'
GROUP BY city, experiment_group
ORDER BY city, experiment_group
""").df()
print(ue_city_exp.to_string(index=False))

print("\n--- Night Orders Margin Sensitivity: Breakeven Analysis ---")
print(con.execute("""
SELECT
    experiment_group,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv,
    ROUND(AVG(discount), 2) AS avg_disc,
    ROUND(AVG(delivery_fee), 2) AS avg_fee,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost), 2) AS avg_rider,
    ROUND(AVG(packaging_cost), 2) AS avg_pkg,
    ROUND(AVG(night_store_cost_allocated), 2) AS avg_store,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm,
    ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS variable_cm_ex_store
FROM fact_orders_enriched
WHERE since_launch = TRUE AND day_part = 'Night'
GROUP BY experiment_group
ORDER BY experiment_group
""").df().to_string(index=False))

print("\n=================================================================")
print("        M4: EXPERIMENT READOUT (RIGOROUS STATISTICAL CHECK)      ")
print("=================================================================")

# User-level dataset combining assignment, city, signup_date, pre-launch day orders, post-launch day & night
user_df = con.execute("""
WITH pre AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_day_orders,
        SUM(gmv) AS pre_day_gmv,
        SUM(contribution_margin) AS pre_day_cm
    FROM fact_orders_enriched
    WHERE since_launch = FALSE
    GROUP BY customer_id
),
post_n AS (
    SELECT
        customer_id,
        COUNT(*) AS post_night_orders,
        SUM(gmv) AS post_night_gmv,
        SUM(net_gmv) AS post_night_net_gmv,
        SUM(contribution_margin) AS post_night_cm,
        SUM(discount) AS post_night_disc
    FROM fact_orders_enriched
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY customer_id
),
post_d AS (
    SELECT
        customer_id,
        COUNT(*) AS post_day_orders,
        SUM(gmv) AS post_day_gmv,
        SUM(contribution_margin) AS post_day_cm
    FROM fact_orders_enriched
    WHERE since_launch = TRUE AND day_part = 'Day'
    GROUP BY customer_id
)
SELECT
    e.customer_id,
    e.experiment_group,
    c.city,
    c.signup_date,
    COALESCE(pre.pre_day_orders, 0) AS pre_day_orders,
    COALESCE(pre.pre_day_gmv, 0.0) AS pre_day_gmv,
    COALESCE(pre.pre_day_cm, 0.0) AS pre_day_cm,
    COALESCE(pn.post_night_orders, 0) AS post_night_orders,
    COALESCE(pn.post_night_gmv, 0.0) AS post_night_gmv,
    COALESCE(pn.post_night_net_gmv, 0.0) AS post_night_net_gmv,
    COALESCE(pn.post_night_cm, 0.0) AS post_night_cm,
    COALESCE(pn.post_night_disc, 0.0) AS post_night_disc,
    COALESCE(pd.post_day_orders, 0) AS post_day_orders,
    COALESCE(pd.post_day_gmv, 0.0) AS post_day_gmv,
    COALESCE(pd.post_day_cm, 0.0) AS post_day_cm,
    (COALESCE(pn.post_night_orders, 0) > 0)::INT AS night_converted
FROM experiment_assignment e
JOIN customers c ON e.customer_id = c.customer_id
LEFT JOIN pre ON e.customer_id = pre.customer_id
LEFT JOIN post_n pn ON e.customer_id = pn.customer_id
LEFT JOIN post_d pd ON e.customer_id = pd.customer_id
""").df()

trt = user_df[user_df["experiment_group"] == "free_delivery"]
ctrl = user_df[user_df["experiment_group"] == "control"]

# 1. SRM check
n_trt, n_ctrl = len(trt), len(ctrl)
n_tot = n_trt + n_ctrl
srm_chi2, srm_p = stats.chisquare([n_trt, n_ctrl], [n_tot / 2, n_tot / 2])
print(f"1. SRM Check: free_delivery={n_trt:,} ({n_trt/n_tot*100:.2f}%), control={n_ctrl:,} ({n_ctrl/n_tot*100:.2f}%), chi2={srm_chi2:.4f}, p={srm_p:.4f}")

# 2. City balance check
ct = pd.crosstab(user_df["city"], user_df["experiment_group"])
city_chi2, city_p, _, _ = stats.chi2_contingency(ct)
print(f"2. City Balance Check: chi2={city_chi2:.4f}, p={city_p:.4f}")
print(ct.to_string())

# 3. Pre-launch A/A checks
def welch_report(name, a, b):
    ma, mb = a.mean(), b.mean()
    diff = ma - mb
    rel = (diff / mb * 100) if mb != 0 else np.nan
    se = np.sqrt(a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    ci_lo, ci_hi = diff - 1.96 * se, diff + 1.96 * se
    ci_lo_r = (ci_lo / mb * 100) if mb != 0 else np.nan
    ci_hi_r = (ci_hi / mb * 100) if mb != 0 else np.nan
    print(f"  {name:<35s} | Trt={ma:9.4f} | Ctrl={mb:9.4f} | Diff={diff:+9.4f} ({rel:+6.2f}%) | 95%CI=[{ci_lo:+.4f}, {ci_hi:+.4f}] | t={t_stat:+.3f} | p={p_val:.4g}")
    return {
        "metric": name, "trt": float(ma), "ctrl": float(mb),
        "diff": float(diff), "rel_pct": float(rel),
        "ci_lo": float(ci_lo), "ci_hi": float(ci_hi),
        "ci_lo_pct": float(ci_lo_r), "ci_hi_pct": float(ci_hi_r),
        "t_stat": float(t_stat), "p_val": float(p_val)
    }

print("\n3. Pre-Launch A/A Balance (Weeks 1-8, before launch):")
welch_report("Pre-launch day orders/user", trt["pre_day_orders"], ctrl["pre_day_orders"])
welch_report("Pre-launch day GMV/user", trt["pre_day_gmv"], ctrl["pre_day_gmv"])

# Signup tenure check
user_df["tenure_days"] = (pd.Timestamp("2026-09-28") - pd.to_datetime(user_df["signup_date"])).dt.days
welch_report("Signup tenure (days)", user_df.loc[user_df["experiment_group"]=="free_delivery", "tenure_days"],
             user_df.loc[user_df["experiment_group"]=="control", "tenure_days"])

print("\n4. Primary & Secondary Experiment Outcomes (Since Launch, Weeks 9-16):")
exp_results = []
exp_results.append(welch_report("Night orders / assigned user", trt["post_night_orders"], ctrl["post_night_orders"]))
exp_results.append(welch_report("Night conversion rate", trt["night_converted"], ctrl["night_converted"]))
exp_results.append(welch_report("Night freq | >=1 night order", trt.loc[trt["post_night_orders"]>0, "post_night_orders"],
                                ctrl.loc[ctrl["post_night_orders"]>0, "post_night_orders"]))
exp_results.append(welch_report("Night GMV / assigned user", trt["post_night_gmv"], ctrl["post_night_gmv"]))
exp_results.append(welch_report("Night CM / assigned user", trt["post_night_cm"], ctrl["post_night_cm"]))
exp_results.append(welch_report("Day orders / assigned user", trt["post_day_orders"], ctrl["post_day_orders"]))
exp_results.append(welch_report("Day CM / assigned user", trt["post_day_cm"], ctrl["post_day_cm"]))
exp_results.append(welch_report("Total orders / assigned user", trt["post_night_orders"] + trt["post_day_orders"],
                                ctrl["post_night_orders"] + ctrl["post_day_orders"]))
exp_results.append(welch_report("Total CM / assigned user", trt["post_night_cm"] + trt["post_day_cm"],
                                ctrl["post_night_cm"] + ctrl["post_day_cm"]))

# Order-level AOV & CM per night order
night_ord = con.execute("""
SELECT experiment_group, gmv, discount, delivery_fee, net_revenue, contribution_margin, night_store_cost_allocated, is_on_time::INT AS on_time, is_refunded::INT AS refunded, refund_gmv
FROM fact_orders_enriched
WHERE since_launch = TRUE AND day_part = 'Night'
""").df()
nt_t = night_ord[night_ord["experiment_group"]=="free_delivery"]
nt_c = night_ord[night_ord["experiment_group"]=="control"]
print("\n5. Order-Level Night Metrics (note: conditioning on placed order!):")
exp_results.append(welch_report("Night AOV (GMV/order)", nt_t["gmv"], nt_c["gmv"]))
exp_results.append(welch_report("Night CM / order (incl. store)", nt_t["contribution_margin"], nt_c["contribution_margin"]))
exp_results.append(welch_report("Night discount / order", nt_t["discount"], nt_c["discount"]))
exp_results.append(welch_report("Night on-time rate", nt_t["on_time"], nt_c["on_time"]))
exp_results.append(welch_report("Night refund indicator", nt_t["refunded"], nt_c["refunded"]))

# 6. Week-by-week novelty effect!
print("\n6. Week-by-Week Night Experiment Lift (Novelty Effect Check):")
wk_user = con.execute("""
WITH wk_orders AS (
    SELECT
        customer_id,
        post_launch_week,
        COUNT(*) AS orders,
        SUM(gmv) AS gmv,
        SUM(contribution_margin) AS cm
    FROM fact_orders_enriched
    WHERE since_launch = TRUE AND day_part = 'Night'
    GROUP BY 1, 2
),
weeks AS (SELECT unnest(range(1, 9)) AS post_launch_week)
SELECT
    w.post_launch_week,
    e.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(COALESCE(o.orders, 0)) AS night_orders,
    AVG(COALESCE(o.orders, 0)) AS orders_per_user,
    VAR_SAMP(COALESCE(o.orders, 0)) AS var_orders,
    AVG(COALESCE(o.cm, 0)) AS cm_per_user
FROM experiment_assignment e
CROSS JOIN weeks w
LEFT JOIN wk_orders o ON e.customer_id = o.customer_id AND w.post_launch_week = o.post_launch_week
GROUP BY 1, 2
ORDER BY 1, 2
""").df()

novelty_rows = []
for wk in range(1, 9):
    sub_t = wk_user[(wk_user["post_launch_week"]==wk) & (wk_user["experiment_group"]=="free_delivery")].iloc[0]
    sub_c = wk_user[(wk_user["post_launch_week"]==wk) & (wk_user["experiment_group"]=="control")].iloc[0]
    diff = sub_t["orders_per_user"] - sub_c["orders_per_user"]
    lift = diff / sub_c["orders_per_user"] * 100
    se = np.sqrt(sub_t["var_orders"]/sub_t["assigned_users"] + sub_c["var_orders"]/sub_c["assigned_users"])
    z = diff / se
    p = 2 * (1 - stats.norm.cdf(abs(z)))
    novelty_rows.append({
        "post_launch_week": wk,
        "calendar_week": wk + 8,
        "trt_orders_per_user": round(sub_t["orders_per_user"], 5),
        "ctrl_orders_per_user": round(sub_c["orders_per_user"], 5),
        "diff": round(diff, 5),
        "lift_pct": round(lift, 2),
        "ci_lo_pct": round((diff - 1.96*se)/sub_c["orders_per_user"]*100, 2),
        "ci_hi_pct": round((diff + 1.96*se)/sub_c["orders_per_user"]*100, 2),
        "p_val": float(p),
        "trt_cm_per_user": round(sub_t["cm_per_user"], 4),
        "ctrl_cm_per_user": round(sub_c["cm_per_user"], 4),
    })
nov_df = pd.DataFrame(novelty_rows)
print(nov_df.to_string(index=False))

# Linear trend test on weekly lift %
slope, intercept, r, p_trend, se_slope = stats.linregress(nov_df["post_launch_week"], nov_df["lift_pct"])
print(f"    Novelty trend (lift % vs week): slope={slope:+.3f} pp/week, r={r:.3f}, p={p_trend:.4f}")

# Check lift by city!
print("\n7. Experiment Lift by City (Night orders per assigned user):")
city_exp = user_df.groupby(["city", "experiment_group"]).agg(
    users=("customer_id", "count"),
    night_orders=("post_night_orders", "sum"),
    orders_per_user=("post_night_orders", "mean"),
    cm_per_user=("post_night_cm", "mean"),
    conv_pct=("night_converted", lambda x: x.mean()*100)
).reset_index()
for city in sorted(user_df["city"].unique()):
    ct_r = city_exp[(city_exp["city"]==city) & (city_exp["experiment_group"]=="free_delivery")].iloc[0]
    cc_r = city_exp[(city_exp["city"]==city) & (city_exp["experiment_group"]=="control")].iloc[0]
    a = user_df[(user_df["city"]==city) & (user_df["experiment_group"]=="free_delivery")]["post_night_orders"]
    b = user_df[(user_df["city"]==city) & (user_df["experiment_group"]=="control")]["post_night_orders"]
    _, p = stats.ttest_ind(a, b, equal_var=False)
    lift = (ct_r["orders_per_user"] - cc_r["orders_per_user"]) / cc_r["orders_per_user"] * 100
    print(f"  {city:<10s} | Trt={ct_r['orders_per_user']:.4f} | Ctrl={cc_r['orders_per_user']:.4f} | Lift={lift:+.2f}% | p={p:.4g} | CM/user Trt={ct_r['cm_per_user']:+.2f} vs Ctrl={cc_r['cm_per_user']:+.2f}")

# Incremental CM calculation for free_delivery vs control (note: fixed store cost!)
tot_night_cm_t = trt["post_night_cm"].sum()
tot_night_cm_c = ctrl["post_night_cm"].sum()
# Marginal unit economics of incremental order (excluding fixed store cost):
var_cm_trt_ord = (nt_t["net_revenue"] - 58.0 - 7.0).mean()
var_cm_ctrl_ord = (nt_c["net_revenue"] - 58.0 - 7.0).mean()
print(f"\n8. Variable CM/order (EXCLUDING fixed ₹2,300/store-night):")
print(f"   Free delivery (₹0 fee):  ₹{var_cm_trt_ord:+.2f} / order")
print(f"   Control (₹25 fee):       ₹{var_cm_ctrl_ord:+.2f} / order")
# Marginal incremental impact per user
inc_orders_per_user = trt["post_night_orders"].mean() - ctrl["post_night_orders"].mean()
var_cm_per_user_trt = trt["post_night_orders"].mean() * var_cm_trt_ord
var_cm_per_user_ctrl = ctrl["post_night_orders"].mean() * var_cm_ctrl_ord
print(f"   Variable Night CM / assigned user: Trt=₹{var_cm_per_user_trt:+.2f} vs Ctrl=₹{var_cm_per_user_ctrl:+.2f} (diff=₹{var_cm_per_user_trt-var_cm_per_user_ctrl:+.2f}/user)")

# Also check pre-post DiD on day orders!
user_df["delta_day_orders"] = user_df["post_day_orders"] - user_df["pre_day_orders"]
print("\n9. Pre-Post Difference-in-Differences on DAY Orders (Habit / Cannibalization Check):")
welch_report("Delta day orders (post - pre)", user_df.loc[user_df["experiment_group"]=="free_delivery", "delta_day_orders"],
             user_df.loc[user_df["experiment_group"]=="control", "delta_day_orders"])

print("\n=================================================================")
print("        BONUS 1: DO NIGHT USERS ORDER MORE DURING THE DAY?       ")
print("=================================================================")
user_df["is_night_user"] = user_df["post_night_orders"] > 0
obs_n = user_df[user_df["is_night_user"]]
obs_d = user_df[~user_df["is_night_user"]]
print("Observational comparison (WARNING: Selection Bias!):")
print(f"  Night users (n={len(obs_n):,}): pre_day_orders={obs_n['pre_day_orders'].mean():.3f}, post_day_orders={obs_n['post_day_orders'].mean():.3f}, delta={obs_n['delta_day_orders'].mean():+.3f}")
print(f"  Day-only    (n={len(obs_d):,}): pre_day_orders={obs_d['pre_day_orders'].mean():.3f}, post_day_orders={obs_d['post_day_orders'].mean():.3f}, delta={obs_d['delta_day_orders'].mean():+.3f}")

# Causal check: within night users' frequency bins AND using experiment assignment as IV/ITT
welch_report("Post-launch day orders (night vs non)", obs_n["post_day_orders"], obs_d["post_day_orders"])
welch_report("PRE-launch day orders (night vs non)", obs_n["pre_day_orders"], obs_d["pre_day_orders"])
welch_report("DiD (post-pre day orders, night vs non)", obs_n["delta_day_orders"], obs_d["delta_day_orders"])

print("\nCorrelation between post_night_orders and post_day_orders / pre_day_orders:")
print("  corr(night, post_day):", round(user_df["post_night_orders"].corr(user_df["post_day_orders"]), 4))
print("  corr(night, pre_day): ", round(user_df["post_night_orders"].corr(user_df["pre_day_orders"]), 4))
print("  corr(night, delta_day):", round(user_df["post_night_orders"].corr(user_df["delta_day_orders"]), 4))

print("\n=================================================================")
print("      BONUS 2: 4-WEEK NIGHT DEMAND FORECAST (WEEKS 17-20)        ")
print("=================================================================")
daily_night = con.execute("""
SELECT
    order_date_ist,
    city,
    COUNT(*) AS night_orders,
    SUM(gmv) AS night_gmv,
    SUM(contribution_margin) AS night_cm
FROM fact_orders_enriched
WHERE since_launch = TRUE AND day_part = 'Night'
GROUP BY 1, 2
ORDER BY 1, 2
""").df()
daily_tot = daily_night.groupby("order_date_ist")["night_orders"].sum().reset_index()
daily_tot["order_date_ist"] = pd.to_datetime(daily_tot["order_date_ist"])
daily_tot["t"] = np.arange(len(daily_tot))
daily_tot["dow"] = daily_tot["order_date_ist"].dt.dayofweek  # 0=Mon..6=Sun

# Weekly totals
wk_tot = con.execute("""
SELECT
    post_launch_week,
    MIN(order_date_ist) AS week_start,
    COUNT(*) AS night_orders,
    SUM(gmv) AS night_gmv,
    SUM(contribution_margin) AS night_cm
FROM fact_orders_enriched
WHERE since_launch = TRUE AND day_part = 'Night'
GROUP BY 1 ORDER BY 1
""").df()
print("Actual weekly night orders (post-launch weeks 1-8):")
print(wk_tot.to_string(index=False))

# Check Day-of-Week seasonality
dow_avg = daily_tot.groupby("dow")["night_orders"].agg(["mean", "std", "count"])
dow_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
dow_avg.index = dow_names
print("\nDay-of-Week seasonality (avg daily night orders):")
print(dow_avg.round(2).to_string())

# Linear trend + DOW dummies OLS on daily data (56 days)
X = pd.get_dummies(daily_tot["dow"], prefix="dow", drop_first=True, dtype=float)
X.insert(0, "t", daily_tot["t"].astype(float))
X.insert(0, "const", 1.0)
y = daily_tot["night_orders"].values.astype(float)
beta, _, _, _ = np.linalg.lstsq(X.values, y, rcond=None)
resid = y - X.values @ beta
sigma = np.sqrt(np.sum(resid**2) / (len(y) - X.shape[1]))
print(f"\nDaily OLS Trend + Day-of-Week model: slope={beta[1]:+.3f} orders/day ({beta[1]*7:+.2f}/week), residual SD={sigma:.2f}")

# Forecast next 28 days (2026-11-23 to 2026-12-20 = post-launch weeks 9-12 / calendar weeks 17-20)
future_dates = pd.date_range("2026-11-23", periods=28, freq="D")
X_fut = pd.DataFrame({"const": 1.0, "t": np.arange(56, 84, dtype=float)})
for d in range(1, 7):
    X_fut[f"dow_{d}"] = (future_dates.dayofweek == d).astype(float)
pred_daily = X_fut.values @ beta

# Exact OLS prediction SE per day
XtX_inv = np.linalg.inv(X.values.T @ X.values)
pred_var_daily = sigma**2 * (1 + np.sum((X_fut.values @ XtX_inv) * X_fut.values, axis=1))
fcst_df = pd.DataFrame({
    "date": future_dates,
    "post_launch_week": (np.arange(28) // 7) + 9,
    "calendar_week": (np.arange(28) // 7) + 17,
    "pred_orders": pred_daily,
    "se_daily": np.sqrt(pred_var_daily)
})
# Aggregate to weekly with correlated SE using X_wk @ XtX_inv @ X_wk.T
fcst_wk_rows = []
for wk in range(9, 13):
    idx = fcst_df["post_launch_week"] == wk
    Xw = X_fut.loc[idx.values].values
    wk_sum_vec = Xw.sum(axis=0)
    wk_mean = float(pred_daily[idx.values].sum())
    # Var of sum of 7 days = 7*sigma^2 + wk_sum_vec^T (sigma^2 XtX_inv) wk_sum_vec
    wk_var = float(sigma**2 * (7 + wk_sum_vec @ XtX_inv @ wk_sum_vec))
    wk_se = np.sqrt(wk_var)
    fcst_wk_rows.append({
        "calendar_week": wk + 8,
        "post_launch_week": wk,
        "week_start": fcst_df.loc[idx, "date"].min().strftime("%Y-%m-%d"),
        "forecast_orders": round(wk_mean),
        "ci_95_lo": round(wk_mean - 1.96 * wk_se),
        "ci_95_hi": round(wk_mean + 1.96 * wk_se),
    })
fcst_wk_df = pd.DataFrame(fcst_wk_rows)
print("\n4-Week Night Demand Forecast (OLS Trend + Day-of-Week):")
print(fcst_wk_df.to_string(index=False))

# Check steady-state average (weeks 4-8 post-launch, excluding launch spike!)
steady_mean = wk_tot.loc[wk_tot["post_launch_week"] >= 4, "night_orders"].mean()
steady_sd = wk_tot.loc[wk_tot["post_launch_week"] >= 4, "night_orders"].std(ddof=1)
print(f"Steady-state benchmark (post-launch weeks 4-8 avg): {steady_mean:.0f} orders/week (SD={steady_sd:.0f})")

# Save summary JSON for report & dashboard
summary = {
    "q1_delivered_orders": int(q1),
    "q2_net_gmv_by_city": q2.to_dict(orient="records"),
    "q3_night_share": q3.to_dict(orient="records")[0],
    "q4_aov": q4.to_dict(orient="records"),
    "q5_on_time": q5.to_dict(orient="records"),
    "q6_cm": q6.to_dict(orient="records"),
    "q7_city_night_cm": q7.to_dict(orient="records"),
    "q8_night_repeat": q8.to_dict(orient="records")[0],
    "q9_refund_rate": q9.to_dict(orient="records"),
    "q10_duplicates_removed": int(q10["dup_rows_removed_total"].iloc[0]),
    "q11_utc_raw_rows": int(q11.loc[q11["source_system"]=="legacy_pos", "raw_rows"].iloc[0]),
    "q12_experiment": q12.to_dict(orient="records"),
    "q12_lift_pct": float((trt_rate - ctrl_rate) / ctrl_rate * 100),
    "srm": {"chi2": float(srm_chi2), "p": float(srm_p), "n_trt": int(n_trt), "n_ctrl": int(n_ctrl)},
    "city_balance": {"chi2": float(city_chi2), "p": float(city_p)},
    "experiment_results": exp_results,
    "novelty_slope_pp_per_week": float(slope),
    "novelty_p_val": float(p_trend),
    "steady_state_weekly_orders": float(steady_mean),
}
with open(os.path.join(OUT_DIR, "analysis_summary.json"), "w") as f:
    json.dump(summary, f, indent=2)

nov_df.to_csv(os.path.join(OUT_DIR, "experiment_novelty_weekly.csv"), index=False)
fcst_df.to_csv(os.path.join(OUT_DIR, "forecast_daily.csv"), index=False)
fcst_wk_df.to_csv(os.path.join(OUT_DIR, "forecast_weekly.csv"), index=False)
ue_hb.to_csv(os.path.join(OUT_DIR, "unit_economics_hour_band.csv"), index=False)
ue_city_dp.to_csv(os.path.join(OUT_DIR, "unit_economics_city_daypart.csv"), index=False)

# Also export compact parquet/csv for Streamlit Cloud deployment (super fast & tiny!)
fact_df = con.execute("""
SELECT
    order_id, customer_id, store_id, city, experiment_group,
    order_date_ist, hour_ist, dow_ist, day_part, hour_band,
    week_num, since_launch, post_launch_week,
    gmv, discount, delivery_fee, promo_code,
    promised_minutes, delivered_minutes, is_on_time,
    refund_gmv, is_refunded, net_gmv,
    net_revenue, rider_cost, packaging_cost,
    night_store_cost_allocated, contribution_margin
FROM fact_orders_enriched
""").df()
# Optimize dtypes for tiny parquet file
for c in ["city", "experiment_group", "day_part", "hour_band", "promo_code", "store_id"]:
    fact_df[c] = fact_df[c].astype("category")
parquet_path = os.path.join(OUT_DIR, "fact_orders_clean.parquet")
fact_df.to_parquet(parquet_path, index=False, compression="zstd")
print(f"\nExported clean fact table to {parquet_path} ({os.path.getsize(parquet_path)/1024/1024:.2f} MB)")

con.close()
