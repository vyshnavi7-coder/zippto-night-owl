# 🦉 Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

[![Streamlit Dashboard](https://img.shields.io/badge/Dashboard-Streamlit%20%2B%20Plotly-4F46E5)](./app.py)
[![SQL Engine](https://img.shields.io/badge/SQL-DuckDB-0F172A)](./sql/zippto_analysis.sql)
[![Report](https://img.shields.io/badge/Report-6--Page%20Executive%20PDF-16A34A)](./report/Zippto_Night_Owl_Report.pdf)

> **Executive Verdict:** **Do not shut down Night Owl blindly — fix pricing & footprint.**
> 1. **End ₹0 free delivery immediately** (enforce the standard ₹25 night fee across all users).
> 2. **Pause or consolidate Hyderabad & Gurugram** from 4 → 2 night-enabled dark stores each.
> 3. **Keep Bengaluru & Mumbai running** — all 8 stores are already contribution-margin positive at the ₹25 fee (+₹10.58 and +₹4.31/order).

---

## 📌 Key Findings at a Glance

| Finding | Evidence |
|---|---|
| **Aggregate night loss masks fixable drags** | Blended night CM is **−₹21.52/order** (−₹6.32L over 8 weeks). Free delivery (₹0 fee) caused **82% of losses (−₹5.19L)**. At ₹25 fee, **Bengaluru (+₹50.1K)** and **Mumbai (+₹17.5K)** already turn a profit! |
| **Store density drives profitability** | Fixed ₹2,300/store-night cost requires **37.1 orders/store-night** to break even at ₹25 fee (vs **61.7** at ₹0 fee). BLR (45.0) & MUM (40.1) clear breakeven; HYD (22.6) & GUR (23.4) fall ~40% short. |
| **Experiment lift is pure novelty decay** | Headline **+14.85% lift** (*p* = 1.66×10⁻¹⁰) crashed at **−4.26 pp/week** (*p* = 0.0022): **+36.6% (Wk 1) → −0.03% (Wk 8, *p* = 0.994)**. Conversion didn't move (*p* = 0.38). Total CM/user fell **−₹14.16** (*p* = 8.4×10⁻⁶). |
| **No daytime habit building** | Post-launch day orders: Night users **3.439** vs Day-only **3.437** (*p* = 0.96); DiD **−0.053** (*p* = 0.089); causal ITT **+0.033** (*p* = 0.28). |
| **Three hidden data traps caught** | (1) Cross-system duplicates: **3,702** on `order_id` vs only **1,133** exact-row matches. (2) UTC timestamps (`102,224` `legacy_pos` rows): ignoring shifts **8,835** night orders! (3) Refund `-R` suffix & **+6h lag**: **4,303** refunds (43%) cross day/night, distorting night refunds +33.7%! |

---

## 📋 The 12 Business Questions — Verified Answer Table

Definitions: **Night** = 00:00–04:00 IST. **Since launch** = ≥ 28 Sep 2026, 00:00 IST. Cleaned, delivered orders only. Full SQL in [`sql/zippto_analysis.sql`](./sql/zippto_analysis.sql).

| # | Question | Verified Answer |
|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** (173,726 post-launch; 143,255 pre-launch) |
| 2 | Net GMV by city since launch (ranked) | 1. **Bengaluru** ₹3,21,23,771.74 · 2. **Mumbai** ₹2,91,64,027.49 · 3. **Gurugram** ₹1,70,17,372.66 · 4. **Hyderabad** ₹1,68,15,852.52 |
| 3 | Share of orders since launch that are night (%) | **16.89%** (29,343 / 173,726) |
| 4 | AOV (GMV) of night and day orders since launch | Night: **₹475.08** · Day: **₹575.30** |
| 5 | On-time % since launch | Night: **80.31%** (15m SLA, actual 12.51m) · Day: **66.58%** (10m SLA, actual 9.12m) |
| 6 | Contribution margin / order since launch | Night: **−₹21.52** (−₹6,31,513) · Day: **+₹97.17** (+₹1,40,30,314) *(Ref-adj: −₹24.36 / +₹94.88)* |
| 7 | City with most negative CM per night order | **Hyderabad (−₹52.14/order)** *(Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77)* |
| 8 | Night repeat rate (≥2 night orders since launch) | **85.72%** (7,687 / 8,968 night buyers) |
| 9 | Refund rate (refunded GMV % of GMV) since launch | Night: **2.72%** · Day: **1.81%** *(Order refund rate: 4.62% vs 2.99%)* |
| 10 | Duplicate order rows removed | **3,702** (1,133 exact-row + 2,569 cross-system/city-variant duplicates) |
| 11 | Raw rows with timestamps in UTC | **102,224** (`source_system = 'legacy_pos'`) |
| 12 | Experiment: night orders / assigned user & % lift | Free Delivery: **0.7467** (15,754/21,098) · Control: **0.6501** (13,589/20,902) · **+14.85% lift** (*p* = 1.66×10⁻¹⁰, decays to −0.03% by Wk 8) |

---

## 🗂️ Repository Structure

```text
zippto_night_owl/
├── app.py                              # Interactive Streamlit Dashboard (M5 + Bonus "Ask the Data" chat)
├── requirements.txt                    # Minimal deps for Streamlit Community Cloud
├── .streamlit/config.toml              # Executive light theme config
├── sql/
│   └── zippto_analysis.sql             # Complete reproducible DuckDB SQL (pipeline + Q1–Q12)
├── scripts/
│   ├── profile_data.py                 # Initial schema & data quality audit
│   ├── profile_deep.py                 # Deep forensic profiler (dupes, -R refunds, +6h lag, store-nights)
│   ├── build_db.py                     # ETL cleaning pipeline → DuckDB database
│   ├── run_analysis.py                 # M2/M3/M4/Bonus statistical engine + Parquet export
│   ├── export_aux.py                   # Store-level, hourly & city-experiment clean summaries
│   ├── generate_charts.py              # Publication-grade Matplotlib charts
│   └── generate_report_pdf.py          # 6-page executive PDF builder (Unicode DejaVuSans)
├── data/
│   └── clean/                          # Clean fact_orders_clean.parquet (8.55 MB) + JSON/CSV summaries
└── report/
    ├── Zippto_Night_Owl_Report.pdf     # Final 6-page Report (Page 1 = 1-page CFO Memo)
    └── charts/                         # High-res PNG charts
```

---

## 🚀 Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Re-run Full Pipeline from Raw Dataset
1. Download `zippto_night_owl_v1.1.zip` and extract its CSV/JSON files into `data/raw/`.
2. Run:
   ```bash
   python scripts/build_db.py
   python scripts/run_analysis.py
   python scripts/export_aux.py
   python scripts/generate_charts.py
   python scripts/generate_report_pdf.py
   ```
   Or execute `sql/zippto_analysis.sql` directly in DuckDB!

---

## ☁️ Live Dashboard Deployment (Streamlit Community Cloud)
1. Push this repo to a **public GitHub repository** (created after 21 Dec 2026).
2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app** → select your repo, branch `main`, main file `app.py` → **Deploy**.
3. No login or secrets required — `data/clean/fact_orders_clean.parquet` (8.55 MB) is already included!
