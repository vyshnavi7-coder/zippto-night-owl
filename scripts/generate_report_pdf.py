import os
import re
import matplotlib
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.lib import colors

# Register DejaVuSans Unicode family so ₹, −, χ², →, ×, ≥, ≤, † render crisply!
FONT_DIR = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
pdfmetrics.registerFont(TTFont("DV", os.path.join(FONT_DIR, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DVI", os.path.join(FONT_DIR, "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("DVBI", os.path.join(FONT_DIR, "DejaVuSans-BoldOblique.ttf")))
pdfmetrics.registerFont(TTFont("DVM", os.path.join(FONT_DIR, "DejaVuSansMono.ttf")))
registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVBI")
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm, mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph as _RLParagraph, Spacer, Table, TableStyle,
    Image, PageBreak, HRFlowable, KeepTogether
)

def _fmt_inline_code(text):
    return re.sub(r"`([^`]+)`", r"<font name='DVM' size='6.3'>\1</font>", str(text))

def Paragraph(text, style, *args, **kwargs):
    return _RLParagraph(_fmt_inline_code(text), style, *args, **kwargs)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHART_DIR = os.path.join(BASE_DIR, "report", "charts")
OUT_PDF = os.path.join(BASE_DIR, "report", "Zippto_Night_Owl_Report.pdf")

NAVY = colors.HexColor("#0F172A")
INDIGO = colors.HexColor("#4F46E5")
TEAL = colors.HexColor("#0F766E")
EMERALD = colors.HexColor("#166534")
EMERALD_BG = colors.HexColor("#DCFCE7")
CRIMSON = colors.HexColor("#991B1B")
CRIMSON_BG = colors.HexColor("#FEE2E2")
AMBER_BG = colors.HexColor("#FEF3C7")
INDIGO_BG = colors.HexColor("#EEF2FF")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")

W, H = A4
MARGIN = 1.45 * cm
CW = W - 2 * MARGIN

styles = getSampleStyleSheet()
S = {
    "kicker": ParagraphStyle("kicker", fontSize=7.2, textColor=INDIGO, fontName="DVB", leading=9.5, spaceAfter=2),
    "title": ParagraphStyle("title", fontSize=15.0, textColor=NAVY, fontName="DVB", leading=18.2, spaceAfter=3),
    "h1": ParagraphStyle("h1", fontSize=11.6, textColor=NAVY, fontName="DVB", leading=14.2, spaceBefore=3, spaceAfter=3),
    "h2": ParagraphStyle("h2", fontSize=8.7, textColor=INDIGO, fontName="DVB", leading=11.0, spaceBefore=4.5, spaceAfter=2),
    "body": ParagraphStyle("body", fontSize=7.2, textColor=NAVY, fontName="DV", leading=9.8, spaceAfter=2.8),
    "body_sm": ParagraphStyle("body_sm", fontSize=6.5, textColor=SLATE, fontName="DV", leading=8.7, spaceAfter=2.0),
    "bullet": ParagraphStyle("bullet", fontSize=7.1, textColor=NAVY, fontName="DV", leading=9.6, leftIndent=10, bulletIndent=2.5, spaceAfter=2.2),
    "tbl_hdr": ParagraphStyle("tbl_hdr", fontSize=6.5, textColor=colors.white, fontName="DVB", leading=8.1),
    "tbl_cell": ParagraphStyle("tbl_cell", fontSize=6.35, textColor=NAVY, fontName="DV", leading=8.1),
    "tbl_cell_b": ParagraphStyle("tbl_cell_b", fontSize=6.35, textColor=NAVY, fontName="DVB", leading=8.1),
    "tbl_mono": ParagraphStyle("tbl_mono", fontSize=5.8, textColor=SLATE, fontName="DVM", leading=7.5),
    "kpi_lbl": ParagraphStyle("kpi_lbl", fontSize=6.2, textColor=SLATE, fontName="DVB", alignment=TA_CENTER, leading=7.8),
    "kpi_val": ParagraphStyle("kpi_val", fontSize=11.5, textColor=NAVY, fontName="DVB", alignment=TA_CENTER, leading=14),
    "kpi_sub": ParagraphStyle("kpi_sub", fontSize=6.0, textColor=SLATE, fontName="DV", alignment=TA_CENTER, leading=7.5),
    "banner": ParagraphStyle("banner", fontSize=9.1, textColor=colors.white, fontName="DVB", leading=12.4),
    "banner_sub": ParagraphStyle("banner_sub", fontSize=7.3, textColor=colors.HexColor("#E2E8F0"), fontName="DV", leading=10.0),
}

def fmt_txt(s):
    return re.sub(r"`([^`]+)`", r"<font name='DVM' size='6.2'>\1</font>", str(s))

def header_footer(canvas, doc):
    canvas.saveState()
    page_num = doc.page
    canvas.setFont("DV", 6.8)
    canvas.setFillColor(SLATE)
    canvas.drawString(MARGIN, 0.85 * cm, "Zippto Night Owl  |  Data Analyst (Gen AI) Round 2 Report  |  Dataset: zippto_night_owl_v1.1")
    canvas.drawRightString(W - MARGIN, 0.85 * cm, f"Page {page_num} of 6")
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(MARGIN, 1.15 * cm, W - MARGIN, 1.15 * cm)
    canvas.restoreState()

def make_table(rows, col_widths, header_bg=NAVY, align_right_cols=None, row_bg_overrides=None):
    data = []
    for r_idx, row in enumerate(rows):
        new_r = []
        for c_idx, cell in enumerate(row):
            if r_idx == 0:
                new_r.append(Paragraph(cell, S["tbl_hdr"]))
            elif isinstance(cell, _RLParagraph):
                new_r.append(cell)
            else:
                new_r.append(Paragraph(cell, S["tbl_cell"]))
        data.append(new_r)
    t = Table(data, colWidths=col_widths, repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
    ]
    for r_idx in range(1, len(rows)):
        bg = LIGHT_BG if r_idx % 2 == 0 else colors.white
        if row_bg_overrides and r_idx in row_bg_overrides:
            bg = row_bg_overrides[r_idx]
        cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), bg))
    if align_right_cols:
        for ci in align_right_cols:
            cmds.append(("ALIGN", (ci, 1), (ci, -1), "RIGHT"))
    t.setStyle(TableStyle(cmds))
    return t

def build_pdf():
    doc = SimpleDocTemplate(
        OUT_PDF, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=1.35 * cm, bottomMargin=1.4 * cm,
        title="Zippto Night Owl: Executive Report & CFO Memo",
        author="Zippto Analytics"
    )
    story = []

    # ==========================================================================
    # PAGE 1: M6 — ONE-PAGE CFO MEMO
    # ==========================================================================
    story.append(Paragraph("M6  ·  EXECUTIVE DECISION MEMORANDUM  (1 PAGE)", S["kicker"]))
    story.append(Paragraph("Zippto Night Owl: Should We Keep Late-Night Delivery?", S["title"]))

    meta = Table([[
        Paragraph("<b>TO:</b> Chief Financial Officer, Zippto", S["body_sm"]),
        Paragraph("<b>FROM:</b> Data Analytics Team", S["body_sm"]),
        Paragraph("<b>PERIOD:</b> 28 Sep – 22 Nov 2026 (8 Weeks)", S["body_sm"]),
        Paragraph("<b>DATA:</b> 316,981 Delivered Orders", S["body_sm"]),
    ]], colWidths=[CW*0.26, CW*0.22, CW*0.29, CW*0.23])
    meta.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 1.0, NAVY),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(meta)
    story.append(Spacer(1, 7))

    # Decision Banner
    banner = Table([[
        Paragraph("RECOMMENDATION: DO NOT SHUT DOWN NIGHT OWL — FIX PRICING &amp; FOOTPRINT", S["banner"]),
    ], [
        Paragraph(
            "<b>(1) End ₹0 free delivery immediately</b> — enforce the standard ₹25 night fee across all users. "
            "<b>(2) Pause or consolidate Hyderabad &amp; Gurugram</b> from 4 → 2 night-enabled dark stores each. "
            "<b>(3) Keep Bengaluru &amp; Mumbai running</b> — all 8 stores are already contribution-margin positive at ₹25 fee.",
            S["banner_sub"]
        )
    ]], colWidths=[CW])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (0, 0), 9),
        ("BOTTOMPADDING", (0, 0), (0, 0), 2),
        ("TOPPADDING", (0, 1), (0, 1), 1),
        ("BOTTOMPADDING", (0, 1), (0, 1), 9),
    ]))
    story.append(banner)
    story.append(Spacer(1, 8))

    # KPI Strip
    kpis = [
        ("NIGHT CM / ORDER", "−₹21.52", "Blended (−₹6.32L / 8 wks)"),
        ("CONTROL (₹25 FEE)", "−₹8.31", "vs −₹32.91 Free Delivery"),
        ("BLR & MUM (₹25 FEE)", "+₹7.68", "+₹67.6K Profit / 8 wks"),
        ("EXPERIMENT LIFT WK 8", "−0.03%", "p = 0.994 (Novelty Gone)"),
        ("DAYTIME HALO (DiD)", "−0.05", "p = 0.089 (No Habit Lift)"),
    ]
    kpi_cells = [[
        Table([[Paragraph(lbl, S["kpi_lbl"])], [Paragraph(val, S["kpi_val"])], [Paragraph(sub, S["kpi_sub"])]],
              colWidths=[CW/5 - 4])
        for lbl, val, sub in kpis
    ]]
    kpi_tbl = Table(kpi_cells, colWidths=[CW/5]*5)
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (0, 0), 0.5, BORDER),
        ("BOX", (1, 0), (1, 0), 0.5, BORDER),
        ("BOX", (2, 0), (2, 0), 0.5, BORDER),
        ("BOX", (3, 0), (3, 0), 0.5, BORDER),
        ("BOX", (4, 0), (4, 0), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 9))

    story.append(Paragraph("Executive Summary: Both CFO &amp; Growth Are Partially Right — But the Fix Is Surgical", S["h2"]))
    story.append(Paragraph(
        "The CFO is right that Night Owl currently burns cash: over the 8 weeks since launch (28 Sep – 22 Nov 2026), "
        "29,343 night orders lost <b>−₹6,31,513</b> (−₹21.52/order, including ₹20.61L in fixed store-night costs across 16 dark stores × 56 nights). "
        "However, aggregate averages mask two fixable drags: <b>₹0 free delivery caused 82% of all losses (−₹5.19L)</b>, "
        "and <b>low store density in Hyderabad &amp; Gurugram</b> drove ~₹100/order in fixed store costs. "
        "Meanwhile, Growth's habit hypothesis is not supported by the data: free delivery's lift decayed to zero by Week 8, and night users show zero spillover to daytime ordering.",
        S["body"]
    ))

    story.append(Paragraph("Three Decisive Pieces of Evidence", S["h2"]))
    story.append(Paragraph(
        "<b>1. Core unit economics work once free delivery ends and store density clears 38 orders/night.</b> "
        "At the ₹25 night fee, each order earns <b>+₹61.99 variable CM</b> (₹126.99 net rev − ₹58 rider − ₹7 packaging), requiring <b>37.1 orders/store-night</b> to cover the ₹2,300 fixed store cost. "
        "Every single store in <b>Bengaluru (45.0 ord/night; +₹10.58/order, +₹50,076 profit)</b> and <b>Mumbai (40.1 ord/night; +₹4.31/order, +₹17,513 profit)</b> is already profitable at ₹25 fee — "
        "even after deducting 22% lost margin on refunds (+₹7.57 and +₹1.33/order). "
        "By contrast, <b>Hyderabad (22.6 ord/night; −₹38.24/order)</b> and <b>Gurugram (23.4 ord/night; −₹37.14/order)</b> sit ~40% below breakeven. "
        "At ₹0 free delivery, breakeven jumps to <b>61.7 orders/store-night</b> — unattainable in any city.",
        S["bullet"]
    ))
    story.append(Paragraph(
        "<b>2. The +14.85% free-delivery lift is a textbook novelty effect that completely evaporated by Week 8.</b> "
        "In the randomized experiment (n = 42,000; SRM p = 0.34, city balance p = 0.49), free delivery lifted 8-week night orders/user from 0.6501 to 0.7467 (+14.85%, p = 1.66×10⁻¹⁰). "
        "However, <b>new-user conversion did not move</b> (21.53% vs 21.18%, p = 0.38) and AOV was unchanged (+₹0.99, p = 0.71). "
        "Week-by-week lift crashed linearly at <b>−4.26 pp/week (p = 0.0022)</b>: from <b>+36.6% in Week 1</b> to <b>+7.5% in Week 7 (ns)</b> and <b>−0.03% in Week 8 (p = 0.994)</b>. "
        "Giving away free delivery destroyed <b>−₹19.17/user</b> in night CM (−₹14.16/user total CM, p = 8.4×10⁻⁶) for zero permanent volume gain.",
        S["bullet"]
    ))
    story.append(Paragraph(
        "<b>3. Growth's daytime habit-building thesis is refuted — while operational friction is higher at night.</b> "
        "Comparing night buyers (n = 8,968) to day-only users (n = 33,032), post-launch daytime orders are virtually identical (<b>3.439 vs 3.437, p = 0.96</b>), "
        "and difference-in-differences (post − pre) is slightly negative (<b>−0.053, p = 0.089</b>). Even the randomized ITT effect of free delivery on daytime orders is indistinguishable from zero (+0.033, p = 0.28). "
        "Night orders also carry a <b>50% higher refund rate</b> (2.72% vs 1.81% of GMV) and <b>37% slower actual delivery</b> (12.51 min vs 9.12 min) masked by a looser 15-min SLA.",
        S["bullet"]
    ))

    story.append(Paragraph("Strategic Options Comparison (Projected 8-Week Run Rate)", S["h2"]))
    opt_rows = [
        ["Option", "Action Summary", "Est. 8-Wk Night CM", "Orders Retained", "Strategic Verdict"],
        ["Status Quo", "Keep 16 stores + 50% free delivery", "−₹6.32 L (loss)", "29,343 (100%)", "Unacceptable cash burn"],
        ["Full Shutdown", "Close Night Owl across all 4 cities", "₹0 (forfeits profit)", "0 (0%)", "Leaves profitable BLR/MUM on table"],
        ["Option A: Pause HYD/GUR", "₹25 fee all users; BLR+MUM only (8 stores)", "+₹1.35 L (est.)*", "~17,596 (~60%)", "Strong immediate cash turnaround"],
        ["Option B: Consolidate", "₹25 fee; BLR+MUM (4 ea) + HYD/GUR (2 ea)", "+₹1.5–1.9 L (est.)†", "~24,000–27,000", "Best upside if SLA stays ≤15 min"],
    ]
    story.append(make_table(opt_rows, [CW*0.18, CW*0.29, CW*0.16, CW*0.15, CW*0.22], row_bg_overrides={3: EMERALD_BG, 4: INDIGO_BG}))
    story.append(Paragraph(
        "<i>*Scaled from observed Control arm (₹25 fee) profit in Bengaluru (+₹50.1K) + Mumbai (+₹17.5K) × 2 (100% of users at ₹25). "
        "†Assumes consolidated Hyderabad/Gurugram hubs retain ≥75–90% of night demand (~38–47 orders/store-night) to clear fixed cost.</i>",
        S["body_sm"]
    ))

    story.append(Paragraph("Key Risks &amp; Mitigations", S["h2"]))
    risk_rows = [
        ["Risk", "Likelihood / Impact", "Mitigation &amp; Guardrail Metric"],
        ["Fee rollback causes temporary churn spike", "Medium / Low", "Phase rollout; monitor Week 1–4 retention in Bengaluru &amp; Mumbai. Expect volume close to Control steady state (+9.8 ord/wk trend)."],
        ["Hub consolidation (4→2) lengthens delivery time", "High / Medium", "Night delivery is already 12.51 min vs 15-min SLA. Pilot 2-hub model in 1 city for 4 weeks; rollback if on-time falls &lt;75% or refund &gt;3.5%."],
        ["NIGHT15 promo quietly erodes margin", "Medium / Medium", "Control orders using NIGHT15 still lose −₹18.80/order (avg disc ₹60). Set minimum cart value (₹699+) to protect contribution margin."],
        ["Unmodeled costs (support, spoilage, night bonuses)", "Low–Med / Med", "Audit true fully-loaded store-night P&amp;L before expanding beyond Bengaluru &amp; Mumbai; track contribution margin net of refunds."],
    ]
    story.append(make_table(risk_rows, [CW*0.29, CW*0.16, CW*0.55]))

    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>30-Day Action Plan:</b> Week 1: Turn off ₹0 free delivery &amp; gate NIGHT15 to carts ≥₹699.  "
        "Week 2: Pause lowest-density night stores in Hyderabad (SHYD00/02) &amp; Gurugram (SGUR00/02) or pilot 2-hub consolidation.  "
        "Week 4: Review BLR/MUM Control-equivalent CM, SLA (≤15 min), and refund rate (&lt;2.5%) before approving any Q1 expansion.",
        ParagraphStyle("plan", fontSize=7.3, fontName="DV", textColor=NAVY, backColor=INDIGO_BG, borderPadding=6, leading=10.2)
    ))

    # ==========================================================================
    # PAGE 2: M1 — DATA QUALITY AUDIT & FORENSIC FIXES
    # ==========================================================================
    story.append(PageBreak())
    story.append(Paragraph("M1  ·  DATA QUALITY AUDIT &amp; CLEANING PIPELINE", S["kicker"]))
    story.append(Paragraph("Forensic Cleaning: Every Issue Found, Quantified &amp; Fixed", S["h1"]))
    story.append(Paragraph(
        "Raw ingestion (`orders.csv`) contains <b>340,249 rows</b> spanning 16 weeks (3 Aug – 22 Nov 2026 IST). "
        "All dimension joins (`customers`, `stores`, `riders`, `experiment_assignment`) passed 100% referential integrity after removing QA test orders (0 rider-city or customer-city mismatches).",
        S["body"]
    ))

    story.append(Image(os.path.join(CHART_DIR, "cleaning_waterfall.png"), width=CW, height=CW * 2.7 / 7.2))
    story.append(Spacer(1, 7))

    dq_rows = [
        ["Issue Type", "Rows Affected (Before)", "After Fix", "Root Cause &amp; Exact Fix Applied", "Why It Matters Business-Wise"],
        ["Duplicate Order IDs", "3,702 dup rows\n(7,404 total rows)", "0 duplicates\n(336,547 rows)", "Deduplicated on <b>order_id</b> (preferring `app` IST &amp; canonical city). Only <b>1,133</b> are exact full-row matches; <b>2,569</b> differ in dirty city (1,794) or source_system/UTC (1,547)!", "Naive `drop_duplicates()` leaves 2,569 phantom orders inflating GMV &amp; order counts by ~0.8%."],
        ["Mixed UTC &amp; IST Timestamps", "102,224 raw rows\n(`legacy_pos` UTC)", "100% IST\n(0 null ts)", "Detected ISO-8601 `...T...Z` exclusively in `legacy_pos`. Converted UTC → IST (+05:30). `app` (238,025 rows) was already IST.", "Ignoring UTC misclassifies <b>all 8,835 legacy night orders</b> as Day &amp; falsely places <b>6,767 morning orders</b> into Night!"],
        ["Dirty City Spellings &amp; Whitespace", "13 raw strings\n(57,029 non-std)", "4 canonical cities", "TRIM + LOWER + mapping: Bangalore/BLR/bengaluru → Bengaluru; Bombay/mumbai → Mumbai; Gurgaon/gurugram → Gurugram; Hyd/hyderabad → Hyderabad.", "Prevents fragmented city rankings (Q2) and wrong store-night margin rollups (Q7)."],
        ["QA / Test Orders", "917 raw rows\n(900 deduped)", "0 test rows\n(335,647 rows)", "Excluded `is_test=TRUE` (100% match `customer_id='C_TEST_QA'`, `order_id` prefix `T*`, `GMV = ₹1`, including 171 rows with ₹75 discount on ₹1 GMV!).", "Prevents distorted AOV, discount rates, and false customer-count errors."],
        ["Refund Rows (-R Suffix &amp; +6h Shift)", "10,128 raw rows\n(10,005 unique)", "10,005 linked\nto orig orders", "Negative GMV (20–100% partial/full, mean 60%). Stripped `-R` suffix to join to delivered orders (100% match). <b>Inherited original order's IST timestamp &amp; day-part!</b>", "Refund timestamps are ALWAYS <b>+6 hrs (+21,600s)</b> after original order — <b>4,303 refunds (43%)</b> cross day/night! Naive night refunds inflate +33.7% (₹5.07L vs ₹3.79L)."],
        ["Cancelled Orders", "8,793 raw rows\n(8,661 valid dedup)", "Excluded from\nKPI base", "Excluded `status='CANCELLED'` (null `delivered_minutes`, 0 refunds matched). Final delivered base = <b>316,981</b> orders.", "Per brief definitions: answer all 12 questions on delivered orders only."],
    ]
    story.append(make_table(dq_rows, [CW*0.14, CW*0.13, CW*0.11, CW*0.35, CW*0.27]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Critical Forensic Proof: UTC→IST Misclassification &amp; Refund +6h Boundary Shift", S["h2"]))
    proof_rows = [
        ["Diagnostic Check", "Naive (Unfixed) Result", "Cleaned (Correct) Result", "Error Prevented"],
        ["Duplicate detection (`drop_duplicates()` vs `order_id`)", "1,133 rows removed", "<b>3,702 rows removed</b>", "+2,569 missed cross-system/city dupes"],
        ["`legacy_pos` night orders (95,320 delivered)", "0 true night (6,767 false morning!)", "<b>8,835 true night orders</b>", "100% of legacy night orders recovered"],
        ["Night refunded GMV (since launch)", "₹5,06,574 (using refund ts)", "<b>₹3,78,998 (orig order ts)</b>", "Fixed +33.7% night refund distortion"],
        ["Day refunded GMV (since launch)", "₹13,76,207 (using refund ts)", "<b>₹15,03,783 (orig order ts)</b>", "Fixed −8.5% day refund understatement"],
        ["Store-night fixed cost spine (16 stores × 56 nights)", "Observed nights only", "<b>All 896 store-nights checked</b>", "Verified 0 zero-order store-nights (min 10 ord)"],
    ]
    story.append(make_table(proof_rows, [CW*0.34, CW*0.22, CW*0.22, CW*0.22]))
    story.append(Spacer(1, 7))
    story.append(Paragraph(
        "<b>Dimension &amp; Integrity Checks Passed:</b> Zero null `created_at_ist`, zero null `delivered_minutes` on delivered orders, "
        "zero negative discounts/fees, zero `discount &gt; gmv` on non-test delivered orders, zero `promo_code`/`discount` mismatches, "
        "and 100% of night orders occurred inside the 16 `night_enabled = TRUE` dark stores (0 night orders pre-launch before 28 Sep 2026).",
        S["body_sm"]
    ))

    # ==========================================================================
    # PAGE 3: M2 — UNIT ECONOMICS & BREAKEVEN
    # ==========================================================================
    story.append(PageBreak())
    story.append(Paragraph("M2  ·  UNIT ECONOMICS &amp; CONTRIBUTION MARGIN", S["kicker"]))
    story.append(Paragraph("Night Contribution Margin Build-Up, City Split &amp; Breakeven", S["h1"]))
    story.append(Paragraph(
        "Per `cost_sheet.json` and `cost_rider_by_hour.csv`: <b>Net Revenue = 22% × (GMV − discount) + delivery fee</b>. "
        "Costs = <b>Rider</b> (₹58 night / ₹42 late eve 22–24h &amp; 04–06h / ₹34 day) + <b>Packaging</b> (₹7/order) + <b>Fixed Night Store Cost</b> (₹2,300 / night-enabled store-night, allocated over that store-night's orders). "
        "All 896 store-nights (16 stores × 56 nights = ₹20,60,800) had ≥10 orders (mean 32.75, median 31, max 66).",
        S["body"]
    ))

    story.append(Image(os.path.join(CHART_DIR, "unit_econ_waterfall.png"), width=CW, height=CW * 2.75 / 8.2))
    story.append(Spacer(1, 3))

    story.append(Paragraph("Contribution Margin by Hour Band (Since Launch)", S["h2"]))
    hb_rows = [
        ["Hour Band", "Orders", "AOV", "Disc", "Fee", "Net Rev", "Rider", "Pkg", "Store", "CM/Ord", "Total CM", "On-Time", "Refund"],
        ["00–04 (Night)", "29,343", "₹475.1", "₹10.8", "₹11.6", "₹113.7", "₹58.0", "₹7.0", "₹70.2", "<b>−₹21.52</b>", "<b>−₹6.32L</b>", "80.3%*", "2.72%"],
        ["06–12 (Morning)", "30,545", "₹573.5", "₹11.6", "₹15.0", "₹138.6", "₹34.0", "₹7.0", "₹0.0", "+₹97.61", "+₹29.82L", "66.5%", "1.88%"],
        ["12–18 (Afternoon)", "49,634", "₹577.3", "₹11.7", "₹15.0", "₹139.4", "₹34.0", "₹7.0", "₹0.0", "+₹98.42", "+₹48.85L", "66.9%", "1.79%"],
        ["18–22 (Evening)", "49,548", "₹574.4", "₹11.8", "₹15.0", "₹138.8", "₹34.0", "₹7.0", "₹0.0", "+₹97.77", "+₹48.45L", "66.1%", "1.78%"],
        ["22–24 (Late Eve)", "14,656", "₹575.5", "₹11.7", "₹15.0", "₹139.0", "₹42.0", "₹7.0", "₹0.0", "+₹90.02", "+₹13.19L", "67.3%", "1.85%"],
    ]
    story.append(make_table(hb_rows,
        [CW*0.145, CW*0.072, CW*0.068, CW*0.060, CW*0.058, CW*0.070, CW*0.060, CW*0.050, CW*0.062, CW*0.092, CW*0.095, CW*0.088, CW*0.080],
        align_right_cols=[1,2,3,4,5,6,7,8,9,10,11,12], row_bg_overrides={1: CRIMSON_BG}))
    story.append(Paragraph("<i>*Night SLA is 15 min (avg actual 12.51 min) vs Day SLA 10 min (avg actual 9.12 min). Refund-adjusted CM (deducting 22% lost margin on refunded GMV): Night −₹24.36/ord vs Day +₹94.88/ord.</i>", S["body_sm"]))

    story.append(Spacer(1, 2))
    story.append(Image(os.path.join(CHART_DIR, "store_breakeven.png"), width=CW, height=CW * 2.75 / 7.6))
    story.append(Spacer(1, 3))

    story.append(Paragraph("Night Margin Decomposition: City × Fee Group (Why Bengaluru &amp; Mumbai Already Work!)", S["h2"]))
    side_tbl = Table([[
        make_table([
            ["City", "Ord/St", "Ctrl CM", "Ctrl Tot", "Ref-Adj", "Trt CM", "Blended"],
            ["Hyderabad", "22.6", "−₹38.24", "−₹92.0K", "−₹40.42", "−₹64.74", "<b>−₹52.14</b>"],
            ["Gurugram", "23.4", "−₹37.14", "−₹88.6K", "−₹40.16", "−₹61.95", "<b>−₹50.65</b>"],
            ["Mumbai", "40.1", "<b>+₹4.31</b>", "+₹17.5K", "+₹1.33", "−₹20.78", "−₹9.41"],
            ["Bengaluru", "45.0", "<b>+₹10.58</b>", "+₹50.1K", "+₹7.57", "−₹12.72", "−₹1.77"],
        ], [CW*0.115, CW*0.075, CW*0.095, CW*0.090, CW*0.090, CW*0.095, CW*0.105],
           align_right_cols=[1,2,3,4,5,6], row_bg_overrides={3: EMERALD_BG, 4: EMERALD_BG}),
        Image(os.path.join(CHART_DIR, "city_exp_cm.png"), width=CW*0.32, height=CW*0.32*2.7/5.5),
    ]], colWidths=[CW*0.67, CW*0.33])
    side_tbl.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("LEFTPADDING",(0,0),(-1,-1),0), ("RIGHTPADDING",(0,0),(-1,-1),0)]))
    story.append(side_tbl)
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "<b>Key Pricing Insight — NIGHT15 Promo:</b> Even in the Control arm (₹25 fee), orders using promo code <b>NIGHT15</b> (2,480 orders, avg discount ₹60.13) lose <b>−₹18.80/order</b> vs −₹5.97/order without promo. "
        "At ₹0 free delivery + NIGHT15, loss deepens to <b>−₹45.24/order</b>. Ending ₹0 delivery fee AND putting a ₹699 minimum basket on NIGHT15 eliminates both negative-margin promos simultaneously.",
        S["body"]
    ))

    # ==========================================================================
    # PAGE 4: M3 — THE 12 BUSINESS QUESTIONS ANSWER TABLE
    # ==========================================================================
    story.append(PageBreak())
    story.append(Paragraph("M3  ·  VERIFIED ANSWER TABLE (ALL 12 QUESTIONS)", S["kicker"]))
    story.append(Paragraph("The 12 Business Questions — Answers &amp; Reproducible DuckDB SQL", S["h1"]))
    story.append(Paragraph(
        "Definitions: <b>Night</b> = 00:00–04:00 IST (all else Day). <b>Since launch</b> = ≥ 28 Sep 2026 00:00 IST. "
        "All queries executed against cleaned tables (`fact_orders_enriched`, `raw_orders`, `orders_dedup`, `experiment_assignment`). "
        "Full executable SQL is published in <b>`sql/zippto_analysis.sql`</b> in the GitHub repository.",
        S["body"]
    ))

    q_data = [
        ["#", "Business Question", "Exact Verified Answer", "SQL Query (DuckDB)"],
        ["1", "Delivered orders after cleaning (all 16 weeks)", "<b>316,981</b> orders\n(173,726 post-launch;\n143,255 pre-launch)", Paragraph("SELECT COUNT(*) FROM fact_orders_enriched;", S["tbl_mono"])],
        ["2", "Net GMV (GMV − refunds) by city since launch, ranked",
         "<b>1. Bengaluru:</b> ₹3,21,23,771.74\n<b>2. Mumbai:</b> ₹2,91,64,027.49\n<b>3. Gurugram:</b> ₹1,70,17,372.66\n<b>4. Hyderabad:</b> ₹1,68,15,852.52",
         Paragraph("SELECT city, ROUND(SUM(net_gmv),2) net_gmv,\n  RANK() OVER (ORDER BY SUM(net_gmv) DESC)\nFROM fact_orders_enriched\nWHERE since_launch GROUP BY city;", S["tbl_mono"])],
        ["3", "Share of orders since launch that are night (%)", "<b>16.89%</b>\n(29,343 night / 173,726 total)",
         Paragraph("SELECT ROUND(100.0*AVG((day_part='Night')::INT),2)\nFROM fact_orders_enriched WHERE since_launch;", S["tbl_mono"])],
        ["4", "AOV (GMV) of night and day orders since launch", "<b>Night: ₹475.08</b>\n<b>Day: ₹575.30</b>\n(Day is +₹100.22 higher)",
         Paragraph("SELECT day_part, ROUND(AVG(gmv),2) AS aov\nFROM fact_orders_enriched\nWHERE since_launch GROUP BY 1;", S["tbl_mono"])],
        ["5", "On-time % (delivered ≤ promised) since launch", "<b>Night: 80.31%</b> (15-min SLA)\n<b>Day: 66.58%</b> (10-min SLA)\n<i>Actual: 12.51 vs 9.12 min</i>",
         Paragraph("SELECT day_part,\n  ROUND(100.0*AVG(is_on_time::INT),2)\nFROM fact_orders_enriched\nWHERE since_launch GROUP BY 1;", S["tbl_mono"])],
        ["6", "Contribution margin / order since launch (incl. store-nights)", "<b>Night: −₹21.52</b> (−₹6,31,513)\n<b>Day: +₹97.17</b> (+₹1,40,30,314)\n<i>Ref-adj: −₹24.36 / +₹94.88</i>",
         Paragraph("SELECT day_part,\n  ROUND(AVG(contribution_margin),2) cm_ord,\n  ROUND(SUM(contribution_margin),2) tot_cm\nFROM fact_orders_enriched\nWHERE since_launch GROUP BY 1;", S["tbl_mono"])],
        ["7", "City with most negative CM per night order", "<b>Hyderabad (−₹52.14 / order)</b>\n(Gurugram −₹50.65, Mumbai −₹9.41,\nBengaluru −₹1.77)",
         Paragraph("SELECT city, ROUND(AVG(contribution_margin),2)\nFROM fact_orders_enriched\nWHERE since_launch AND day_part='Night'\nGROUP BY 1 ORDER BY 2 ASC LIMIT 1;", S["tbl_mono"])],
        ["8", "Night repeat rate (≥2 night orders since launch)", "<b>85.72%</b>\n(7,687 / 8,968 night buyers;\navg 3.27 orders/buyer)",
         Paragraph("WITH c AS (SELECT customer_id, COUNT(*) n\n  FROM fact_orders_enriched WHERE since_launch\n  AND day_part='Night' GROUP BY 1)\nSELECT ROUND(100.0*AVG((n>=2)::INT),2) FROM c;", S["tbl_mono"])],
        ["9", "Refund rate (refunded GMV % of GMV) since launch", "<b>Night: 2.72%</b> (₹3.79L / ₹1.39Cr)\n<b>Day: 1.81%</b> (₹15.04L / ₹8.31Cr)\n<i>Order rate: 4.62% vs 2.99%</i>",
         Paragraph("SELECT day_part,\n  ROUND(100.0*SUM(refund_gmv)/SUM(gmv),2)\nFROM fact_orders_enriched\nWHERE since_launch GROUP BY 1;", S["tbl_mono"])],
        ["10", "Duplicate order rows removed", "<b>3,702</b> rows removed\n(1,133 exact; 2,569 cross-system\n&amp; dirty-city variant pairs)",
         Paragraph("SELECT (SELECT COUNT(*) FROM raw_orders)\n  - (SELECT COUNT(*) FROM orders_dedup);", S["tbl_mono"])],
        ["11", "Raw rows with timestamps stamped in UTC", "<b>102,224</b> raw rows\n(`source_system = 'legacy_pos'`,\nISO-8601 `...T...Z` format)",
         Paragraph("SELECT COUNT(*) FROM raw_orders\nWHERE source_system = 'legacy_pos';", S["tbl_mono"])],
        ["12", "Experiment: night orders / assigned user &amp; % lift", "<b>Free Delivery: 0.7467</b> (15,754 / 21,098)\n<b>Control: 0.6501</b> (13,589 / 20,902)\n<b>Lift: +14.85%</b> (+0.0966, p=1.66e−10)",
         Paragraph("WITH n AS (SELECT customer_id, COUNT(*) o\n  FROM fact_orders_enriched WHERE since_launch\n  AND day_part='Night' GROUP BY 1)\nSELECT e.experiment_group,\n  ROUND(AVG(COALESCE(n.o,0)),4) ord_per_user\nFROM experiment_assignment e\nLEFT JOIN n USING(customer_id) GROUP BY 1;", S["tbl_mono"])],
    ]
    story.append(make_table(q_data, [CW*0.04, CW*0.26, CW*0.29, CW*0.41]))
    story.append(Spacer(1, 9))

    story.append(Paragraph("Reconciliation &amp; Subtle Definition Notes", S["h2"]))
    story.append(Paragraph("• <b>Q10 Breakdown:</b> 3,702 removed duplicate rows comprise 3,461 non-test DELIVERED, 16 test DELIVERED, 123 REFUNDED, 101 non-test CANCELLED, and 1 test CANCELLED. Every duplicated `order_id` appeared exactly twice.", S["bullet"]))
    story.append(Paragraph("• <b>Q6 Store-Night Cost Reconciliation:</b> Direct total cost (16 night-enabled stores × 56 dates × ₹2,300) = <b>₹20,60,800.00</b>. Sum of `night_store_cost_allocated` across all 29,343 night orders = <b>₹20,60,800.00</b> (exact match, ₹70.23/order average).", S["bullet"]))
    story.append(Paragraph("• <b>Q6 Refund Sensitivity:</b> Following `cost_sheet.json` notes literally gives Night CM = <b>−₹21.52/order</b>. Deducting the lost 22% gross margin on refunded GMV gives <b>−₹24.36/order</b>. Even if full refunded GMV is deducted, Night CM is <b>−₹34.44/order</b>. Strategic direction is unchanged in every convention.", S["bullet"]))
    story.append(Paragraph("• <b>Q12 Denominator Discipline:</b> All 42,000 assigned users (including the ~78.6% who placed 0 night orders!) are kept in the denominator via `LEFT JOIN` to prevent survivorship bias.", S["bullet"]))

    # ==========================================================================
    # PAGE 5: M4 — EXPERIMENT READOUT & NOVELTY EFFECT
    # ==========================================================================
    story.append(PageBreak())
    story.append(Paragraph("M4  ·  RANDOMIZED EXPERIMENT READOUT (FREE DELIVERY VS CONTROL)", S["kicker"]))
    story.append(Paragraph("Experiment Readout: SRM, Balance, Effects &amp; Novelty Decay", S["h1"]))
    story.append(Paragraph(
        "Randomization assigned all <b>42,000 customers</b> on 28 Sep 2026 to <b>free_delivery (₹0 night fee; n=21,098)</b> vs "
        "<b>control (₹25 night fee; n=20,902)</b>. Day delivery fee stayed ₹15 for both groups — compliance was <b>100% clean</b> with zero contamination.",
        S["body"]
    ))

    # Validation Badges Table
    val_rows = [
        ["Randomization / Integrity Check", "Statistic", "p-value", "Status &amp; Note"],
        ["Sample Ratio Mismatch (50/50 split)", "χ² = 0.9147  (50.23% vs 49.77%)", "0.3389", "<b>PASS</b> — No assignment bias"],
        ["City Distribution Balance (4 cities)", "χ² = 2.4062", "0.4925", "<b>PASS</b> — Even across all 4 cities"],
        ["Pre-Launch A/A: Day Orders / User (Wk 1–8)", "3.4076 vs 3.4141  (−0.19%)", "0.8257", "<b>PASS</b> — Identical pre-launch activity"],
        ["Pre-Launch A/A: Day GMV / User (Wk 1–8)", "₹1,961.8 vs ₹1,972.9  (−0.56%)", "0.5337", "<b>PASS</b> — Identical spend baseline"],
        ["Pre-Launch Signup Tenure (days)", "253.6 vs 256.6  (−2.95 days)", "0.0088", "<b>CHECKED</b> — 1.15% diff; CUPED-adj lift = +0.0969 vs +0.0966 raw!"],
    ]
    story.append(make_table(val_rows, [CW*0.33, CW*0.26, CW*0.09, CW*0.32], row_bg_overrides={5: AMBER_BG}))
    story.append(Spacer(1, 7))

    story.append(Image(os.path.join(CHART_DIR, "experiment_novelty.png"), width=CW, height=CW * 3.0 / 8.2))
    story.append(Spacer(1, 6))

    story.append(Paragraph("Primary &amp; Secondary Outcomes (Welch Two-Sample Tests, 95% CIs)", S["h2"]))
    exp_rows = [
        ["Metric (Unit)", "Free Delivery", "Control", "Abs Diff", "Lift %", "95% CI (Diff)", "p-value", "Conclusion"],
        ["Night orders / assigned user", "0.7467", "0.6501", "+0.0966", "+14.85%", "[+0.067, +0.126]", "1.66e−10", "Sig (novelty!)"],
        ["Night conversion rate (≥1 ord)", "21.53%", "21.18%", "+0.35 pp", "+1.67%", "[−0.43, +1.14 pp]", "0.377", "<b>Not Sig</b>"],
        ["Night freq | ≥1 night order*", "3.4685", "3.0703", "+0.3982", "+12.97%", "[+0.329, +0.467]", "2.17e−29", "Sig (freq driver)"],
        ["Night GMV / assigned user", "₹355.09", "₹308.51", "+₹46.57", "+15.10%", "[+32.0, +61.1]", "3.47e−10", "Sig (novelty!)"],
        ["Night CM / assigned user", "−₹24.58", "−₹5.41", "<b>−₹19.17</b>", "<b>−354.6%</b>", "[−20.5, −17.8]", "4.88e−174", "<b>Destroys CM</b>"],
        ["Day orders / assigned user", "3.4539", "3.4213", "+0.0326", "+0.95%", "[−0.026, +0.091]", "0.275", "<b>Not Sig</b>"],
        ["Total CM / assigned user", "₹311.97", "₹326.13", "<b>−₹14.16</b>", "<b>−4.34%</b>", "[−20.4, −7.9]", "8.43e−06", "<b>Net Value Loss</b>"],
        ["Night AOV (GMV / order)*", "₹475.54", "₹474.54", "+₹0.99", "+0.21%", "[−4.19, +6.18]", "0.707", "<b>Not Sig</b>"],
        ["Night CM / order (incl. store)*", "−₹32.91", "−₹8.31", "<b>−₹24.60</b>", "−295.8%", "[−25.9, −23.3]", "9.31e−299", "<b>−₹25 fee hit</b>"],
        ["Night refund rate (order %)*", "4.68%", "4.56%", "+0.13 pp", "+2.84%", "[−0.35, +0.61 pp]", "0.598", "<b>Not Sig</b>"],
    ]
    story.append(make_table(exp_rows,
        [CW*0.23, CW*0.095, CW*0.085, CW*0.085, CW*0.085, CW*0.15, CW*0.115, CW*0.155],
        align_right_cols=[1,2,3,4,6], row_bg_overrides={5: CRIMSON_BG, 7: CRIMSON_BG}))
    story.append(Paragraph("<i>*Conditional on placed order (interpret with caution vs ITT user-level metrics). Variable night CM/order (excl. fixed store cost): Free Delivery +₹37.26 vs Control +₹61.99 (−₹12.48/user net!).</i>", S["body_sm"]))

    story.append(Paragraph("Could the Experiment Result Be Wrong? (Honest Uncertainty &amp; Threats to Validity)", S["h2"]))
    story.append(Paragraph("• <b>Week-by-week novelty decay:</b> Wk 1 (+36.6%, p&lt;1e−16) → Wk 2 (+27.2%) → Wk 3 (+12.1%) → Wk 4 (+14.4%) → Wk 5 (+10.2%) → Wk 6 (+12.5%) → Wk 7 (+7.5%, p=0.062 ns) → Wk 8 (<b>−0.03%, p=0.994</b>). Treating the 8-week average as permanent would catastrophically misprice Night Owl!", S["bullet"]))
    story.append(Paragraph("• <b>SUTVA / Fixed store cost sharing:</b> Both treatment &amp; control share the same 16 dark stores, so allocating fixed store costs equally across groups understates the true marginal cost impact slightly. However, even on pure <i>variable</i> CM/user (excluding store costs), free delivery STILL loses <b>−₹12.48/user</b> (+₹27.82 vs +₹40.30).", S["bullet"]))
    story.append(Paragraph("• <b>Tenure imbalance (p=0.0088):</b> Treatment users signed up 2.95 days later on average. Regression adjustment controlling for `pre_orders` + `tenure_days` shifts the treatment effect from `+0.09658` to `+0.09692` orders/user — confirming zero bias.", S["bullet"]))
    story.append(Paragraph("• <b>City heterogeneity:</b> Lift varied across cities (Gurugram +21.9%, Mumbai +18.1%, Bengaluru +10.7%, Hyderabad +10.5%), yet free delivery destroyed CM/user in <i>every single city</i> (−₹16.4 to −₹24.1/user).", S["bullet"]))

    # ==========================================================================
    # PAGE 6: M7 — AI JUDGMENT & BONUS ANALYSES
    # ==========================================================================
    story.append(PageBreak())
    story.append(Paragraph("M7  ·  AI JUDGMENT  &amp;  BONUS ANALYSES (+30 PTS)", S["kicker"]))
    story.append(Paragraph("AI Judgment, Daytime Habit Check &amp; 4-Week Demand Forecast", S["h1"]))

    story.append(Paragraph("M7 · Honest AI Judgment: Where AI Helped, How We Verified &amp; Where It Was Wrong", S["h2"]))
    ai_rows = [
        ["Dimension", "Specific, Honest Account"],
        ["<b>Where AI Helped</b>", "Accelerated DuckDB SQL pipeline authoring, Streamlit + Plotly dashboard scaffolding, ReportLab PDF layout, and statistical test boilerplate (Welch t-tests, SRM χ², OLS trend + DoW prediction intervals). Freed ~70% of build time for deep forensic profiling and business reasoning."],
        ["<b>How We Checked Every Output</b>", "(1) Cross-verified Python/pandas counts against independent DuckDB SQL queries (0 discrepancies across 316,981 rows). (2) Reconciled store-night fixed cost total (16 × 56 × ₹2,300 = ₹20,60,800) directly against row-level allocated sum. (3) Ran pre-launch A/A tests, CUPED regression check for the tenure imbalance, and refund-adjusted CM sensitivities. (4) Inspected raw duplicate pairs and refund rows manually."],
        ["<b>Concrete Place #1 Where First-Pass / AI Was Wrong</b>", "<b>Naive Deduplication &amp; Refund Join:</b> Standard AI-suggested pandas cleanup (`orders.drop_duplicates()`) removed only <b>1,133</b> exact-row duplicates — silently missing <b>2,569 duplicate order_ids</b> whose twin arrived from `legacy_pos` (UTC) or with a dirty city spelling (`mumbai ` vs `Mumbai`). Catching this via `groupby('order_id')` prevented +2,569 phantom orders!"],
        ["<b>Concrete Place #2 Where First-Pass / AI Was Wrong</b>", "<b>Refund `-R` Suffix &amp; +6h Timestamp Trap:</b> Initial join `ref.merge(deliv, on='order_id')` returned <b>0 / 10,005 matches</b>! Inspection revealed the `-R` suffix (`O0306630-R`). Worse, aggregating refunds by their own timestamp shifted <b>4,303 refunds (43%)</b> across the day/night boundary (+6h lag), inflating night refunded GMV by <b>+33.7%</b> (₹5.07L vs true ₹3.79L)."],
        ["<b>Bonus Analytical Catch</b>", "Headline experiment summaries can look dazzling (+14.85% lift, p=1.66e−10!) and tempt a premature 'ship it' verdict — checking week-by-week lift revealed the decay to −0.03% by Week 8."],
    ]
    story.append(make_table(ai_rows, [CW*0.24, CW*0.76]))
    story.append(Spacer(1, 9))

    story.append(Paragraph("Bonus Analyses: Daytime Habit Check &amp; 4-Week Night Demand Forecast", S["h2"]))
    story.append(Image(os.path.join(CHART_DIR, "bonus_habit_forecast.png"), width=CW, height=CW * 2.8 / 8.2))
    story.append(Spacer(1, 6))

    b_tbl = Table([[
        make_table([
            ["Bonus 1: Habit Check Metric", "Night Users", "Day-Only", "Diff (p-val)"],
            ["Pre-launch day orders/user", "3.454", "3.399", "+0.055 (0.13)"],
            ["Post-launch day orders/user", "3.439", "3.437", "+0.002 (0.96)"],
            ["DiD (post − pre day orders)", "−0.015", "+0.038", "−0.053 (0.089)"],
            ["Causal ITT (Trt vs Ctrl day)", "3.454 (Trt)", "3.421 (Ctrl)", "+0.033 (0.28)"],
        ], [CW*0.22, CW*0.095, CW*0.095, CW*0.11]),
        make_table([
            ["Cal. Wk", "Start Date", "OLS Fcst", "95% CI", "Steady Bench"],
            ["Wk 17", "23 Nov", "3,436", "3,268–3,603", "3,568"],
            ["Wk 18", "30 Nov", "3,384", "3,204–3,564", "3,568"],
            ["Wk 19", "07 Dec", "3,332", "3,139–3,525", "3,568"],
            ["Wk 20", "14 Dec", "3,281", "3,073–3,488", "3,568"],
        ], [CW*0.075, CW*0.09, CW*0.08, CW*0.125, CW*0.095], align_right_cols=[2,3,4]),
    ]], colWidths=[CW*0.525, CW*0.475])
    b_tbl.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING",(0,0),(-1,-1),0), ("RIGHTPADDING",(0,0),(-1,-1),4)]))
    story.append(b_tbl)
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>Forecast Interpretation:</b> The daily OLS Trend + Day-of-Week model (residual SD = 25.5 ord/day) projects a mild decline (−7.4 ord/wk) "
        "because Weeks 1–3 include the free-delivery novelty spike. Splitting by arm reveals <b>Free Delivery fell sharply (−61.4 ord/wk, p=0.0017)</b> "
        "while <b>Control grew modestly (+9.8 ord/wk, p=0.23)</b>. True post-promo baseline is therefore <b>~3,400–3,570 night orders/week</b> across 4 cities "
        "(~1,900–2,000/week in Bengaluru + Mumbai alone).",
        S["body"]
    ))

    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>Bonus 3 — Live \"Ask the Data\" Chat in Dashboard:</b> The public Streamlit dashboard includes a self-contained natural-language analytics assistant "
        "that answers questions about profitability, city losses, breakeven density, novelty decay, refunds, data quality, habit checks, and forecasts — "
        "displaying the exact DuckDB SQL query behind every response, with zero API key or login required.",
        ParagraphStyle("b3", fontSize=7.2, fontName="DV", textColor=NAVY, backColor=INDIGO_BG, borderPadding=6, leading=10.0)
    ))

    story.append(Spacer(1, 8))
    story.append(Paragraph("Deliverables Index", S["h2"]))
    story.append(Paragraph(
        "• <b>Interactive Dashboard (M5 + Bonus 3):</b> `app.py` (Streamlit + Plotly, 5 tabs, global filters by City, Hour Band, Week, Experiment Group, Store Drill-Down).<br/>"
        "• <b>SQL Pipeline &amp; 12 Queries (M1–M3):</b> `sql/zippto_analysis.sql` (reproducible DuckDB SQL from raw CSVs to enriched fact table &amp; Q1–Q12).<br/>"
        "• <b>Python Engine:</b> `scripts/profile_data.py`, `profile_deep.py`, `build_db.py`, `run_analysis.py`, `export_aux.py`, `generate_charts.py`, `generate_report_pdf.py`.",
        S["body_sm"]
    ))

    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    print("PDF report generated successfully at:", OUT_PDF)
    print(f"Size: {os.path.getsize(OUT_PDF)/1024:.1f} KB")

if __name__ == "__main__":
    build_pdf()
