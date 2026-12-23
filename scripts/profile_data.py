import os
import pandas as pd
import numpy as np

RAW_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")

orders = pd.read_csv(os.path.join(RAW_DIR, "orders.csv"), low_memory=False)
customers = pd.read_csv(os.path.join(RAW_DIR, "customers.csv"), low_memory=False)
stores = pd.read_csv(os.path.join(RAW_DIR, "stores.csv"), low_memory=False)
riders = pd.read_csv(os.path.join(RAW_DIR, "riders.csv"), low_memory=False)
exp = pd.read_csv(os.path.join(RAW_DIR, "experiment_assignment.csv"), low_memory=False)

print("================ SHAPES ================")
for name, df in [("orders", orders), ("customers", customers), ("stores", stores), ("riders", riders), ("exp", exp)]:
    print(f"{name}: {df.shape}")

print("\n================ ORDERS NULLS ================")
print(orders.isna().sum())

print("\n================ ORDERS STATUS ================")
print(orders["status"].value_counts(dropna=False))

print("\n================ ORDERS SOURCE_SYSTEM ================")
print(orders["source_system"].value_counts(dropna=False))

print("\n================ CREATED_AT PATTERNS BY SOURCE_SYSTEM ================")
orders["has_Z"] = orders["created_at"].astype(str).str.endswith("Z")
orders["has_T"] = orders["created_at"].astype(str).str.contains("T", na=False)
orders["has_plus"] = orders["created_at"].astype(str).str.contains(r"\+", na=False)
orders["has_offset"] = orders["created_at"].astype(str).str.contains(r"T.*(\+|-|Z)", regex=True, na=False)
orders["str_len"] = orders["created_at"].astype(str).str.len()
print(orders.groupby(["source_system", "has_Z", "has_T", "has_plus", "str_len"], dropna=False).size())

print("\nSample created_at per group:")
for k, g in orders.groupby(["source_system", "has_Z", "has_T", "has_plus"], dropna=False):
    print(f"  {k}: {g['created_at'].head(3).tolist()}")

print("\n================ ORDERS CITY (RAW repr) ================")
for val, cnt in orders["city"].value_counts(dropna=False).items():
    print(f"  {repr(val)}: {cnt}")

print("\n================ IS_TEST ================")
print(orders["is_test"].value_counts(dropna=False))
print("is_test breakdown by status:")
print(orders.groupby(["is_test", "status"], dropna=False).size())
print("is_test breakdown by customer prefix / pattern:")
test_rows = orders[orders["is_test"] == True]
print(test_rows.head(10).to_string())
print("Check if non-is_test rows share customer_id with is_test rows:")
test_custs = set(test_rows["customer_id"].unique())
print(f"Unique test customer_ids: {len(test_custs)}")
print(f"Sample test customer_ids: {sorted(list(test_custs))[:10]}")
print("Orders with customer_id matching TEST/QA/DEV etc:")
print(orders[orders["customer_id"].astype(str).str.contains("TEST|QA|DEV|INT|BOT", case=False, na=False)]["is_test"].value_counts(dropna=False))
print("Orders with customer_id not in customers.csv:")
missing_cust = orders[~orders["customer_id"].isin(customers["customer_id"])]
print(f"Count: {len(missing_cust)}, is_test breakdown:")
print(missing_cust["is_test"].value_counts(dropna=False))
print(missing_cust.head(5).to_string())

print("\n================ ORDERS STORE_ID & RIDER_ID CHECKS ================")
print("store_id not in stores.csv:", (~orders["store_id"].isin(stores["store_id"])).sum())
print("rider_id not in riders.csv:", (~orders["rider_id"].isin(riders["rider_id"])).sum())
print("Unique store_ids:", orders["store_id"].nunique())
print("Unique rider_ids:", orders["rider_id"].nunique())

print("\n================ DUPLICATES ANALYSIS ================")
print("Exact full-row duplicates (keep='first'):", orders.duplicated(keep="first").sum())
print("Duplicates on (order_id, status) (keep='first'):", orders.duplicated(subset=["order_id", "status"], keep="first").sum())
print("Duplicates on order_id (keep='first'):", orders.duplicated(subset=["order_id"], keep="first").sum())
dup_by_status = orders[orders.duplicated(subset=["order_id", "status"], keep=False)]
print("Breakdown of (order_id, status) dupes by status:")
print(dup_by_status["status"].value_counts())
# Check if rows with duplicate (order_id, status) are identical on all columns
dup_all_check = dup_by_status.groupby(["order_id", "status"]).nunique(dropna=False)
print("Columns that ever differ within same (order_id, status):")
for c in dup_all_check.columns:
    n_diff = (dup_all_check[c] > 1).sum()
    if n_diff > 0:
        print(f"  {c}: {n_diff} groups differ")

# Sample differing duplicates if any
for c in dup_all_check.columns:
    if (dup_all_check[c] > 1).sum() > 0:
        sample_oid = dup_all_check[dup_all_check[c] > 1].index[0][0]
        print(f"\nSample differing duplicate for col={c}, order_id={sample_oid}:")
        print(orders[orders["order_id"] == sample_oid].to_string())

print("\nCheck exact duplicates on non-status-dup rows (e.g., is_test=True dupes):")
print(orders[orders.duplicated(keep="first")].groupby(["is_test", "status"], dropna=False).size())
print(orders[orders.duplicated(subset=["order_id", "status"], keep="first")].groupby(["is_test", "status"], dropna=False).size())

print("\n================ REFUNDS ANALYSIS ================")
refunds = orders[orders["status"] == "REFUNDED"]
print(f"Refund rows: {len(refunds)}, unique order_ids: {refunds['order_id'].nunique()}")
print(refunds.describe(include="all").to_string())
print("\nSample refund rows and their linked order_id rows:")
sample_ref_oids = refunds["order_id"].dropna().unique()[:5]
print(orders[orders["order_id"].isin(sample_ref_oids)].sort_values(["order_id", "status"]).to_string())
# Check if every refund order_id has a matching DELIVERED row
ref_oids = set(refunds["order_id"].unique())
deliv_oids = set(orders[orders["status"] == "DELIVERED"]["order_id"].unique())
other_oids = set(orders[~orders["status"].isin(["DELIVERED", "REFUNDED"])]["order_id"].unique())
print(f"Refund oids in DELIVERED: {len(ref_oids & deliv_oids)} / {len(ref_oids)}")
print(f"Refund oids in OTHER status: {len(ref_oids & other_oids)} / {len(ref_oids)}")
print(f"Refund oids ONLY refunded: {len(ref_oids - deliv_oids - other_oids)} / {len(ref_oids)}")

# Check GMV signs
print("\nGMV sign by status:")
orders["gmv_sign"] = np.where(orders["gmv"] < 0, "neg", np.where(orders["gmv"] == 0, "zero", "pos"))
print(orders.groupby(["status", "gmv_sign"], dropna=False).size())

print("\n================ NUMERIC RANGES & ANOMALIES ================")
for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    print(f"\n--- {col} by status ---")
    print(orders.groupby("status")[col].describe())

print("\n================ PROMO CODES ================")
print(orders["promo_code"].value_counts(dropna=False))
print(orders.groupby("promo_code", dropna=False)[["discount", "delivery_fee", "gmv"]].agg(["count", "mean", "min", "max"]))

print("\n================ DIMENSIONS CHECK ================")
print("customers duplicates:", customers["customer_id"].duplicated().sum())
print("customers city:", customers["city"].value_counts(dropna=False).to_dict())
print("customers signup_date min/max:", customers["signup_date"].min(), customers["signup_date"].max())
print("stores duplicates:", stores["store_id"].duplicated().sum())
print("stores night_enabled by city:")
print(stores.groupby(["city", "night_enabled"]).size())
print("riders duplicates:", riders["rider_id"].duplicated().sum())
print("riders city:", riders["city"].value_counts(dropna=False).to_dict())
print("exp duplicates:", exp["customer_id"].duplicated().sum())
print("exp groups:", exp["experiment_group"].value_counts(dropna=False).to_dict())
print("exp assigned_at:", exp["assigned_at"].value_counts(dropna=False).to_dict())
print("customers in exp:", customers["customer_id"].isin(exp["customer_id"]).sum(), "/", len(customers))
print("exp in customers:", exp["customer_id"].isin(customers["customer_id"]).sum(), "/", len(exp))

print("\n================ CITY MISMATCH BETWEEN ORDERS AND STORE ================")
ord_store = orders[["order_id", "city", "store_id", "is_test"]].merge(stores[["store_id", "city"]], on="store_id", suffixes=("_ord", "_store"))
ord_store["city_ord_norm"] = ord_store["city_ord"].astype(str).str.strip().str.lower()
ord_store["city_store_norm"] = ord_store["city_store"].astype(str).str.strip().str.lower()
mismatch = ord_store[ord_store["city_ord_norm"] != ord_store["city_store_norm"]]
print("City mismatches between orders.city (stripped/lower) and stores.city:")
print(mismatch.groupby(["city_ord", "city_store"], dropna=False).size())

print("\n================ CHECK DUPLICATES IN ORDERS.CITY VS TIMESTAMPS ================")
# Check delivered rows with missing delivered_minutes or weird values
print("Delivered with null delivered_minutes:", orders[(orders["status"]=="DELIVERED") & (orders["delivered_minutes"].isna())].shape[0])
print("Delivered with delivered_minutes <= 0:", orders[(orders["status"]=="DELIVERED") & (orders["delivered_minutes"]<=0)].shape[0])
print("Delivered with discount > gmv:", orders[(orders["status"]=="DELIVERED") & (orders["discount"]>orders["gmv"])].shape[0])
print("Delivered with discount < 0:", orders[(orders["status"]=="DELIVERED") & (orders["discount"]<0)].shape[0])
print("Delivered with delivery_fee < 0:", orders[(orders["status"]=="DELIVERED") & (orders["delivery_fee"]<0)].shape[0])
print("Delivered with delivery_fee unique values:", sorted(orders[orders["status"]=="DELIVERED"]["delivery_fee"].dropna().unique().tolist()))
print("Delivered with promised_minutes unique values:", sorted(orders[orders["status"]=="DELIVERED"]["promised_minutes"].dropna().unique().tolist()))

print("\n================ CHECK REFUNDED AMOUNTS VS ORIGINAL ORDER GMV ================")
dedup = orders.drop_duplicates(subset=["order_id", "status"], keep="first")
deliv = dedup[dedup["status"] == "DELIVERED"][["order_id", "gmv", "discount", "delivery_fee"]].rename(columns={"gmv":"orig_gmv", "discount":"orig_disc", "delivery_fee":"orig_fee"})
ref = dedup[dedup["status"] == "REFUNDED"][["order_id", "gmv", "discount", "delivery_fee", "created_at"]].rename(columns={"gmv":"ref_gmv", "discount":"ref_disc", "delivery_fee":"ref_fee", "created_at":"ref_at"})
rj = ref.merge(deliv, on="order_id", how="left")
rj["ratio"] = (-rj["ref_gmv"]) / rj["orig_gmv"]
print("Refund ratio (-ref_gmv / orig_gmv) summary:")
print(rj["ratio"].describe())
print("Exact full refunds (|ratio - 1| < 1e-6):", ((rj["ratio"] - 1).abs() < 1e-6).sum(), "/", len(rj))
print("Partial refunds (ratio < 0.9999):", (rj["ratio"] < 0.9999).sum())
print("Over refunds (ratio > 1.0001):", (rj["ratio"] > 1.0001).sum())
print("Sample refund ratios:")
print(rj.head(10).to_string())
