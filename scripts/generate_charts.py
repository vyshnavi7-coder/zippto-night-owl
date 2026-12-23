import os
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data", "clean")
CHART_DIR = os.path.join(BASE_DIR, "report", "charts")
os.makedirs(CHART_DIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.6,
    "figure.dpi": 200,
})

NAVY = "#0F172A"
INDIGO = "#4F46E5"
TEAL = "#0F766E"
CRIMSON = "#DC2626"
ROSE = "#E11D48"
EMERALD = "#16A34A"
SKY = "#0EA5E9"
AMBER = "#D97706"
SLATE = "#64748B"

# Load data
df = pd.read_parquet(os.path.join(DATA_DIR, "fact_orders_clean.parquet"))
nov = pd.read_csv(os.path.join(DATA_DIR, "experiment_novelty_weekly.csv"))
fcst_w = pd.read_csv(os.path.join(DATA_DIR, "forecast_weekly.csv"))
stores = pd.read_csv(os.path.join(DATA_DIR, "store_summary.csv"))
wf = pd.read_csv(os.path.join(DATA_DIR, "cleaning_waterfall.csv"))
ue_hb = pd.read_csv(os.path.join(DATA_DIR, "unit_economics_hour_band.csv"))
wk_grp = pd.read_csv(os.path.join(DATA_DIR, "weekly_by_group.csv"))

# 1. Cleaning Waterfall Chart
fig, ax = plt.subplots(figsize=(7.2, 2.7))
labels = ["Raw\norders.csv", "Dedup on\norder_id", "Remove\ntest orders", "Separate\nrefunds (-R)", "Delivered\nonly"]
vals = wf["rows"].values / 1000.0
colors = [SLATE, INDIGO, INDIGO, AMBER, EMERALD]
bars = ax.bar(labels, vals, color=colors, width=0.58, edgecolor="none")
for b, raw_v, rem in zip(bars, wf["rows"].values, wf["removed"].values):
    txt = f"{raw_v:,}" + (f"\n(−{rem:,})" if rem > 0 else "")
    ax.text(b.get_x() + b.get_width()/2, b.get_height() + 5, txt, ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=NAVY)
ax.set_ylabel("Rows (Thousands)", fontsize=8.5, color=NAVY)
ax.set_ylim(0, 405)
ax.set_title("Data Cleaning Funnel: 340,249 Raw Rows → 316,981 Clean Delivered Orders", fontsize=10, fontweight="bold", color=NAVY, pad=10)
ax.grid(axis="y", alpha=0.7)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(os.path.join(CHART_DIR, "cleaning_waterfall.png"), bbox_inches="tight")
plt.close(fig)

# 2. Unit Economics Waterfall Comparison (Day vs Night Control vs Night Free Delivery)
fig, axes = plt.subplots(1, 3, figsize=(8.2, 3.0), sharey=True)
slices = [
    ("Day Orders\n(₹15 Fee · n=144,383)", df[(df["since_launch"]) & (df["day_part"]=="Day")]),
    ("Night · Control\n(₹25 Fee · n=13,589)", df[(df["since_launch"]) & (df["day_part"]=="Night") & (df["experiment_group"]=="control")]),
    ("Night · Free Delivery\n(₹0 Fee · n=15,754)", df[(df["since_launch"]) & (df["day_part"]=="Night") & (df["experiment_group"]=="free_delivery")]),
]
for ax, (title, sub) in zip(axes, slices):
    goods = (0.22 * (sub["gmv"] - sub["discount"])).mean()
    fee = sub["delivery_fee"].mean()
    net_rev = goods + fee
    rider = -sub["rider_cost"].mean()
    pkg = -sub["packaging_cost"].mean()
    store = -sub["night_store_cost_allocated"].mean()
    cm = net_rev + rider + pkg + store

    xs = ["Net\nRev", "Rider", "Pkg", "Store\nNight", "CM /\nOrder"]
    heights = [net_rev, abs(rider), abs(pkg), abs(store), abs(cm)]
    bottoms = [0, net_rev + rider, net_rev + rider + pkg, net_rev + rider + pkg + store, min(0, cm)]
    bar_cols = [SKY, CRIMSON, "#F97316", "#991B1B", EMERALD if cm >= 0 else CRIMSON]
    bars = ax.bar(xs, heights, bottom=bottoms, color=bar_cols, width=0.62)
    labels_txt = [f"₹{net_rev:.0f}", f"−₹{abs(rider):.0f}", f"−₹{abs(pkg):.0f}", f"−₹{abs(store):.0f}", f"₹{cm:+.1f}"]
    for b, lbl, y_top, is_cm in zip(bars, labels_txt, [net_rev, net_rev, net_rev+rider, net_rev+rider+pkg, max(0, cm)], [False, False, False, False, True]):
        yp = (cm - 6 if cm < 0 else cm + 4) if is_cm else y_top + 4
        va = "top" if (is_cm and cm < 0) else "bottom"
        ax.text(b.get_x() + b.get_width()/2, yp, lbl, ha="center", va=va, fontsize=7.5, fontweight="bold",
                color=(EMERALD if (is_cm and cm >= 0) else (CRIMSON if is_cm else NAVY)))
    ax.axhline(0, color=NAVY, linewidth=0.9)
    ax.set_title(title, fontsize=8.8, fontweight="bold", color=NAVY, pad=8)
    ax.grid(axis="y", alpha=0.5)
    ax.set_axisbelow(True)
    ax.set_ylim(-55, 165)
    ax.tick_params(axis="x", labelsize=7.5)
axes[0].set_ylabel("₹ per Delivered Order", fontsize=8.5, color=NAVY)
fig.suptitle("Per-Order Contribution Margin Build-Up (Since Launch, Cost Sheet Formula)", fontsize=10.5, fontweight="bold", color=NAVY, y=1.03)
fig.tight_layout()
fig.savefig(os.path.join(CHART_DIR, "unit_econ_waterfall.png"), bbox_inches="tight")
plt.close(fig)

# 3. Store-Level Density vs Control CM/Order (Breakeven Scatter)
fig, ax = plt.subplots(figsize=(7.6, 3.0))
st_n = stores[stores["night_enabled"] == True].copy()
city_colors = {"Bengaluru": EMERALD, "Mumbai": SKY, "Gurugram": AMBER, "Hyderabad": CRIMSON}
for city, grp in st_n.groupby("city"):
    ax.scatter(grp["avg_orders_per_night"], grp["ctrl_night_cm_per_order"],
               s=grp["night_orders"]/18, color=city_colors[city], label=city, alpha=0.9, edgecolor="white", linewidth=0.8)
ax.axhline(0, color=NAVY, linestyle="--", linewidth=1.0, label="Breakeven (₹0 CM)")
ax.axvline(37.1, color=TEAL, linestyle=":", linewidth=1.3, label="Breakeven: 37.1 ord/night @ ₹25 fee")
ax.axhspan(-50, 0, color="#FEE2E2", alpha=0.25, zorder=0)
ax.axhspan(0, 22, color="#DCFCE7", alpha=0.25, zorder=0)
ax.text(21.2, 16, "PROFITABLE ZONE\n(All 4 Bengaluru + All 4 Mumbai stores)", fontsize=7.3, color=TEAL, fontweight="bold")
ax.text(25.2, -39, "LOSS ZONE\nAll 4 Gurugram + 4 Hyderabad stores\n(~40% below breakeven)", fontsize=7.0, color=CRIMSON, fontweight="bold", va="center")
ax.set_xlabel("Avg Night Orders / Store-Night (All Arms, 56 Nights)", fontsize=8.5, color=NAVY)
ax.set_ylabel("Control (₹25 Fee) CM / Order (₹)", fontsize=8.5, color=NAVY)
ax.set_title("Store-Night Order Density Drives Profitability (Fixed Cost = ₹2,300 / Store-Night)", fontsize=9.8, fontweight="bold", color=NAVY, pad=8)
ax.set_xlim(20, 49)
ax.set_ylim(-50, 22)
ax.legend(loc="lower right", fontsize=7.2, frameon=True, facecolor="white", ncol=2, borderpad=0.5)
ax.grid(alpha=0.5)
fig.tight_layout()
fig.savefig(os.path.join(CHART_DIR, "store_breakeven.png"), bbox_inches="tight")
plt.close(fig)

# 4. City x Experiment Group Night CM Bar
fig, ax = plt.subplots(figsize=(5.5, 2.7))
ce = (
    df[(df["since_launch"]) & (df["day_part"]=="Night")]
    .groupby(["city", "experiment_group"], observed=True)["contribution_margin"]
    .mean().reset_index()
)
cities = ["Hyderabad", "Gurugram", "Mumbai", "Bengaluru"]
x = np.arange(len(cities))
w = 0.35
ctrl_v = [ce[(ce["city"]==c)&(ce["experiment_group"]=="control")]["contribution_margin"].values[0] for c in cities]
trt_v = [ce[(ce["city"]==c)&(ce["experiment_group"]=="free_delivery")]["contribution_margin"].values[0] for c in cities]
b1 = ax.bar(x - w/2, ctrl_v, w, color=TEAL, label="Control (₹25 fee)")
b2 = ax.bar(x + w/2, trt_v, w, color=ROSE, label="Free Delivery (₹0 fee)")
for bar in list(b1) + list(b2):
    v = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2, v + (2.0 if v >= 0 else -2.5), f"₹{v:+.1f}",
            ha="center", va="bottom" if v >= 0 else "top", fontsize=7.0, fontweight="bold", color=NAVY)
ax.axhline(0, color=NAVY, linewidth=0.9)
ax.set_xticks(x)
ax.set_xticklabels(cities, fontsize=8.5)
ax.set_ylabel("CM / Night Order (₹)", fontsize=8.5)
ax.set_ylim(-80, 26)
ax.set_title("Night CM / Order by City & Fee Group", fontsize=9.5, fontweight="bold", color=NAVY)
ax.legend(fontsize=7.5, frameon=False, loc="upper left")
ax.grid(axis="y", alpha=0.5)
fig.tight_layout()
fig.savefig(os.path.join(CHART_DIR, "city_exp_cm.png"), bbox_inches="tight")
plt.close(fig)

# 5. Experiment Novelty Decay + Weekly Orders/User
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 3.0))
wks = nov["post_launch_week"]
ax1.fill_between(wks, nov["ci_lo_pct"], nov["ci_hi_pct"], color=INDIGO, alpha=0.16, label="95% CI")
ax1.plot(wks, nov["lift_pct"], "-o", color=INDIGO, linewidth=2.3, markersize=6, label="Lift % vs Control")
for xw, yw in zip(wks, nov["lift_pct"]):
    ax1.text(xw, yw + 3.2, f"{yw:+.1f}%", ha="center", fontsize=6.9, fontweight="bold", color=NAVY)
ax1.axhline(0, color=CRIMSON, linestyle="--", linewidth=1.0)
ax1.set_xticks(wks)
ax1.set_xlabel("Weeks Since Launch", fontsize=8.5)
ax1.set_ylabel("Night Orders / User Lift (%)", fontsize=8.5)
ax1.set_ylim(-14, 53)
ax1.set_title("Novelty Decay: +36.6% → −0.03%\n(Slope: −4.26 pp/wk, p = 0.0022)", fontsize=9.2, fontweight="bold", color=NAVY)
ax1.grid(alpha=0.5)
ax1.legend(fontsize=7.2, frameon=False)

ax2.plot(wks, nov["trt_orders_per_user"], "-o", color=ROSE, linewidth=2.2, markersize=5.5, label="Free Delivery (₹0 fee)")
ax2.plot(wks, nov["ctrl_orders_per_user"], "-s", color=TEAL, linewidth=2.2, markersize=5.5, label="Control (₹25 fee)")
ax2.set_xticks(wks)
ax2.set_xlabel("Weeks Since Launch", fontsize=8.5)
ax2.set_ylabel("Night Orders / Assigned User", fontsize=8.5)
ax2.set_ylim(0.068, 0.118)
ax2.set_title("Weekly Night Orders / Assigned User\n(Lines Converge Fully by Week 8)", fontsize=9.2, fontweight="bold", color=NAVY)
ax2.grid(alpha=0.5)
ax2.legend(fontsize=7.2, frameon=False)
fig.tight_layout()
fig.savefig(os.path.join(CHART_DIR, "experiment_novelty.png"), bbox_inches="tight")
plt.close(fig)

# 6. Bonus: Habit Check + 4-Week Forecast
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 2.8))
cats = ["Night Users\n(n=8,968)", "Day-Only Users\n(n=33,032)"]
pre_v = [3.454, 3.399]
post_v = [3.439, 3.437]
xc = np.arange(2)
bw = 0.32
b1 = ax1.bar(xc - bw/2, pre_v, bw, color="#94A3B8", label="Pre-Launch (Wk 1–8)")
b2 = ax1.bar(xc + bw/2, post_v, bw, color=SKY, label="Post-Launch (Wk 9–16)")
for b in list(b1) + list(b2):
    ax1.text(b.get_x() + b.get_width()/2, b.get_height() + 0.012, f"{b.get_height():.3f}", ha="center", fontsize=7.5, fontweight="bold", color=NAVY)
ax1.set_xticks(xc)
ax1.set_xticklabels(cats, fontsize=8.2)
ax1.set_ylabel("Day Orders / User", fontsize=8.5)
ax1.set_ylim(3.2, 3.62)
ax1.set_title("Bonus 1: Daytime Habit Check\n(Post Diff = +0.002, p = 0.96 · Zero Halo)", fontsize=9.0, fontweight="bold", color=NAVY)
ax1.legend(fontsize=7.2, frameon=False)
ax1.grid(axis="y", alpha=0.5)

act_w = wk_grp[wk_grp["day_part"] == "Night"].groupby("post_launch_week")["orders"].sum().reset_index()
ax2.plot(act_w["post_launch_week"], act_w["orders"], "-o", color=NAVY, linewidth=2.2, markersize=5, label="Actual (Wk 1–8)")
ax2.fill_between(fcst_w["post_launch_week"], fcst_w["ci_95_lo"], fcst_w["ci_95_hi"], color=INDIGO, alpha=0.18, label="95% Pred. Interval")
ax2.plot(fcst_w["post_launch_week"], fcst_w["forecast_orders"], "--o", color=INDIGO, linewidth=2.2, markersize=5, label="OLS + DoW Forecast")
ax2.axhline(3568, color=TEAL, linestyle=":", linewidth=1.2, label="Wk 4–8 Avg (3,568/wk)")
ax2.set_xticks(list(range(1, 13)))
ax2.set_xlabel("Post-Launch Week (9–12 = Cal. Wk 17–20)", fontsize=8.2)
ax2.set_ylabel("Night Orders / Week", fontsize=8.5)
ax2.set_ylim(2950, 4150)
ax2.set_title("Bonus 2: 4-Week Night Demand Forecast\n(Novelty Spike Drives OLS Downward Slope)", fontsize=9.0, fontweight="bold", color=NAVY)
ax2.legend(fontsize=6.8, frameon=False, loc="lower left")
ax2.grid(alpha=0.5)
fig.tight_layout()
fig.savefig(os.path.join(CHART_DIR, "bonus_habit_forecast.png"), bbox_inches="tight")
plt.close(fig)

print("All 6 report charts generated successfully in:", CHART_DIR)
