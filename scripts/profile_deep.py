import os
import pandas as pd
import numpy as np

RAW_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
orders = pd.read_csv(os.path.join(RAW_DIR, "orders.csv"), low_memory=False)
stores = pd.read_csv(os.path.join(RAW_DIR, "stores.csv"), low_memory=False)

print("=== 1. DUPLICATES DEEP DIVE ===")
print("Total raw rows:", len(orders))
print("Exact full-row duplicates:", orders.duplicated(keep="first").sum())
print("Duplicate order_id (keep=first):", orders.duplicated(subset=["order_id"], keep="first").sum())
print("Duplicate (order_id, status):", orders.duplicated(subset=["order_id", "status"], keep="first").sum())

dup_oids = orders[orders.duplicated(subset=["order_id"], keep=False)]
print("Rows involved in dup order_id:", len(dup_oids), "unique order_ids:", dup_oids["order_id"].nunique())
print("Distribution of duplicate counts per order_id:")
print(dup_oids.groupby("order_id").size().value_counts().sort_index())

# Check if duplicates differ in any column
grp_nunique = dup_oids.groupby("order_id").nunique(dropna=False)
print("Cols that ever differ across same order_id:")
for c in grp_nunique.columns:
    n = (grp_nunique[c] > 1).sum()
    if n > 0:
        print(f"  {c}: {n}")

# Breakdown of removed duplicate rows by (status, is_test, source_system)
dups_removed = orders[orders.duplicated(subset=["order_id"], keep="first")]
print("\nRemoved dup rows by status & is_test:")
print(dups_removed.groupby(["status", "is_test"], dropna=False).size())
print("\nRemoved dup rows by source_system:")
print(dups_removed["source_system"].value_counts(dropna=False))

print("\n=== 2. TEST ORDERS DEEP DIVE ===")
print("is_test==True:", (orders["is_test"]==True).sum())
print("customer_id=='C_TEST_QA':", (orders["customer_id"]=="C_TEST_QA").sum())
print("order_id starts with 'T':", orders["order_id"].str.startswith("T").sum())
print("is_test==True & customer_id!='C_TEST_QA':", ((orders["is_test"]==True) & (orders["customer_id"]!="C_TEST_QA")).sum())
print("is_test==False & customer_id=='C_TEST_QA':", ((orders["is_test"]==False) & (orders["customer_id"]=="C_TEST_QA")).sum())
print("is_test==False & discount > gmv:", ((orders["is_test"]==False) & (orders["discount"] > orders["gmv"])).sum())
print("is_test==True & discount > gmv:", ((orders["is_test"]==True) & (orders["discount"] > orders["gmv"])).sum())
print("is_test==True unique gmv values:", sorted(orders[orders["is_test"]==True]["gmv"].unique().tolist())[:15])
print("is_test==False min gmv (non-refund):", orders[(orders["is_test"]==False) & (orders["status"]!="REFUNDED")]["gmv"].min())

# Check if any test orders have refund rows
test_oids = set(orders[orders["is_test"]==True]["order_id"].unique())
ref_base_oids = set(orders[orders["status"]=="REFUNDED"]["order_id"].str.replace(r"-R$", "", regex=True).unique())
print("Test orders that have a refund row:", len(test_oids & ref_base_oids))

print("\n=== 3. REFUNDS (-R SUFFIX) DEEP DIVE ===")
dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
dedup["base_order_id"] = dedup["order_id"].str.replace(r"-R$", "", regex=True)
deliv = dedup[dedup["status"]=="DELIVERED"].copy()
canc = dedup[dedup["status"]=="CANCELLED"].copy()
ref = dedup[dedup["status"]=="REFUNDED"].copy()

print(f"Dedup counts -> DELIVERED: {len(deliv)}, CANCELLED: {len(canc)}, REFUNDED: {len(ref)}")
print("Any non-REFUNDED ending with -R?", dedup[(dedup["status"]!="REFUNDED") & (dedup["order_id"].str.endswith("-R"))].shape[0])
print("Any REFUNDED NOT ending with -R?", dedup[(dedup["status"]=="REFUNDED") & (~dedup["order_id"].str.endswith("-R"))].shape[0])

rj = ref.merge(deliv, left_on="base_order_id", right_on="order_id", how="left", suffixes=("_ref", "_orig"))
print("Refund matched to DELIVERED:", rj["order_id_orig"].notna().sum(), "/", len(rj))
print("Refund matched to CANCELLED:", ref["base_order_id"].isin(canc["order_id"]).sum())
print("Refund city matches orig city?", (rj["city_ref"].str.strip().str.lower() == rj["city_orig"].str.strip().str.lower()).sum(), "/", len(rj))
print("Refund store_id matches orig?", (rj["store_id_ref"] == rj["store_id_orig"]).sum(), "/", len(rj))
rj["ratio"] = (-rj["gmv_ref"]) / rj["gmv_orig"]
print("Refund ratio (-ref_gmv / orig_gmv):")
print(rj["ratio"].describe())
print("Exact full refunds:", ((rj["ratio"] - 1.0).abs() < 1e-4).sum())
print("Partial refunds (ratio < 0.9999):", (rj["ratio"] < 0.9999).sum())
print("Check if refund created_at differs from orig created_at (UTC/IST normalized):")
def to_ist(s, src):
    dt = pd.to_datetime(s, format="mixed", utc=False)
    return dt

rj_sample = rj[["order_id_ref", "source_system_ref", "created_at_ref", "source_system_orig", "created_at_orig", "gmv_ref", "gmv_orig", "ratio"]].head(10)
print(rj_sample.to_string())

# Parse IST accurately
def parse_to_ist(df):
    ist_list = pd.Series(index=df.index, dtype="datetime64[ns]")
    utc_mask = df["source_system"] == "legacy_pos"
    ist_mask = ~utc_mask
    ist_list.loc[utc_mask] = (pd.to_datetime(df.loc[utc_mask, "created_at"], utc=True) + pd.Timedelta(hours=5, minutes=30)).dt.tz_localize(None)
    ist_list.loc[ist_mask] = pd.to_datetime(df.loc[ist_mask, "created_at"])
    return ist_list

dedup["ts_ist"] = parse_to_ist(dedup)
print("\n=== 4. DATE RANGE & NIGHT SHIFT FROM UTC -> IST ===")
print("Non-test, non-refund date range (IST):")
nt = dedup[(dedup["is_test"]==False) & (dedup["status"]=="DELIVERED")].copy()
print("  min:", nt["ts_ist"].min(), "max:", nt["ts_ist"].max())
nt["date_ist"] = nt["ts_ist"].dt.date
print("  unique dates:", nt["date_ist"].nunique())
# Weekly order counts
nt["week_num"] = ((nt["ts_ist"] - pd.Timestamp("2026-08-03 00:00:00")).dt.days // 7) + 1
nt["hour_ist"] = nt["ts_ist"].dt.hour
nt["is_night_ist"] = nt["hour_ist"].isin([0,1,2,3])
print("\nWeekly delivered orders (all vs night):")
wk = nt.groupby("week_num").agg(
    min_date=("date_ist", "min"),
    max_date=("date_ist", "max"),
    total_orders=("order_id", "count"),
    night_orders=("is_night_ist", "sum")
)
wk["night_pct"] = (100 * wk["night_orders"] / wk["total_orders"]).round(2)
print(wk.to_string())

# Check naive hour vs IST hour for legacy_pos UTC rows
raw_legacy = nt[nt["source_system"]=="legacy_pos"].copy()
raw_legacy["naive_hour"] = pd.to_datetime(raw_legacy["created_at"].str.replace("Z","")).dt.hour
raw_legacy["naive_is_night"] = raw_legacy["naive_hour"].isin([0,1,2,3])
print("\nlegacy_pos UTC rows misclassified if timezone ignored:")
print(pd.crosstab(raw_legacy["naive_is_night"], raw_legacy["is_night_ist"], margins=True))

print("\n=== 5. STORE-NIGHTS CHECK ===")
since_launch = nt[nt["ts_ist"] >= pd.Timestamp("2026-09-28 00:00:00")].copy()
night_sl = since_launch[since_launch["is_night_ist"]].copy()
print("Since launch night delivered orders by store night_enabled:")
night_sl = night_sl.merge(stores, on="store_id", suffixes=("_ord", "_store"))
print(night_sl["night_enabled"].value_counts(dropna=False))
print("Unique dates since launch:", since_launch["date_ist"].nunique())
print("Min/Max date since launch:", since_launch["date_ist"].min(), since_launch["date_ist"].max())
night_enabled_stores = stores[stores["night_enabled"]==True]["store_id"].nunique()
print(f"Night-enabled stores: {night_enabled_stores}, total expected store-nights: {night_enabled_stores * since_launch['date_ist'].nunique()}")
observed_sn = night_sl.groupby(["store_id", "date_ist"]).size()
print(f"Observed store-nights with >=1 order: {len(observed_sn)}")
print(f"Zero-order store-nights: {night_enabled_stores * since_launch['date_ist'].nunique() - len(observed_sn)}")
print("Store-nights orders min/median/mean/max:", observed_sn.min(), observed_sn.median(), round(observed_sn.mean(),2), observed_sn.max())

# Check day orders at night hours before launch?
pre_launch = nt[nt["ts_ist"] < pd.Timestamp("2026-09-28 00:00:00")]
print("Pre-launch night orders (00:00-04:00 IST):", pre_launch["is_night_ist"].sum())
print("Pre-launch hours present:", sorted(pre_launch["hour_ist"].unique().tolist()))
print("Post-launch hours present:", sorted(since_launch["hour_ist"].unique().tolist()))
print("Check if night orders in stores with night_enabled=False exist:", (night_sl["night_enabled"]==False).sum())

# Check refund dates vs original order dates (does refund happen on different hour/date?)
ref_check = ref.merge(deliv, left_on="base_order_id", right_on="order_id", suffixes=("_ref", "_orig"))
ref_check["ts_ref_ist"] = parse_to_ist(ref_check.rename(columns={"source_system_ref":"source_system", "created_at_ref":"created_at"}))
ref_check["ts_orig_ist"] = parse_to_ist(ref_check.rename(columns={"source_system_orig":"source_system", "created_at_orig":"created_at"}))
diff_sec = (ref_check["ts_ref_ist"] - ref_check["ts_orig_ist"]).dt.total_seconds()
print("\nRefund timestamp minus original order timestamp (seconds):")
print(diff_sec.describe())
print("Ref hour != orig hour:", (ref_check["ts_ref_ist"].dt.hour != ref_check["ts_orig_ist"].dt.hour).sum())
print("Ref is_night != orig is_night:", (ref_check["ts_ref_ist"].dt.hour.isin([0,1,2,3]) != ref_check["ts_orig_ist"].dt.hour.isin([0,1,2,3])).sum())
