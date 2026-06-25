"""
KampGlobal Integrated Business Dashboard
=========================================
A multi-page Streamlit dashboard covering:
  - Executive KPI Summary
  - Farm Operations Analytics
  - Foundation (Meals) Analytics
  - Financial Overview + Quarterly P&L PDF export
  - Data Entry Forms (farm, meals, revenue, expenses)

Authentication via st.secrets.
All data stored in SQLite via SQLAlchemy.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sqlalchemy import create_engine, text
from datetime import datetime, date
import os
import io

# ── PDF generation ──────────────────────────────────────────────────────────
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

# ════════════════════════════════════════════════════════════════════════════
# 1. CONFIGURATION & CONSTANTS
# ════════════════════════════════════════════════════════════════════════════

DB_PATH = "kampglobal.db"
PAGE_TITLE = "KampGlobal Dashboard"

# Revenue targets (in UGX millions) from the business brief
REVENUE_TARGETS = {
    3:  500,    # Month 3  target
    6:  1_500,  # Month 6  target
    12: 4_000,  # Month 12 target
    18: 8_000,  # Month 18 target
    24: 15_000, # Month 24 target
}

KAMPGLOBAL_GREEN = "#2E7D32"
KAMPGLOBAL_GOLD  = "#F9A825"
KAMPGLOBAL_BLUE  = "#1565C0"

# Company colour palette for charts
COMPANY_COLORS = {
    "KampFarm":       "#2E7D32",
    "KampBuild":      "#1565C0",
    "KampTech":       "#6A1B9A",
    "KampFoundation": "#E65100",
    "KampLogistics":  "#00695C",
    "KampMedia":      "#AD1457",
}

# ════════════════════════════════════════════════════════════════════════════
# 2. DATABASE SETUP
# ════════════════════════════════════════════════════════════════════════════

@st.cache_resource
def get_engine():
    """Return a cached SQLAlchemy engine connected to the SQLite database."""
    engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
    return engine


def init_db(engine):
    """Create all tables if they do not already exist."""
    ddl = """
    -- Daily farm production log
    CREATE TABLE IF NOT EXISTS farm_production (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        entry_date    DATE    NOT NULL,
        crop_name     TEXT    NOT NULL,
        quantity_kg   REAL    NOT NULL DEFAULT 0,
        unit_price    REAL    NOT NULL DEFAULT 0,
        notes         TEXT,
        created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    -- Foundation meals served
    CREATE TABLE IF NOT EXISTS foundation_meals (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        entry_date    DATE    NOT NULL,
        meal_type     TEXT    NOT NULL,
        beneficiaries INTEGER NOT NULL DEFAULT 0,
        location      TEXT,
        notes         TEXT,
        created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    -- Monthly revenue by company
    CREATE TABLE IF NOT EXISTS monthly_revenue (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        revenue_month DATE    NOT NULL,  -- stored as YYYY-MM-01
        company       TEXT    NOT NULL,
        amount_ugx    REAL    NOT NULL DEFAULT 0,
        notes         TEXT,
        created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    -- Monthly expenses
    CREATE TABLE IF NOT EXISTS monthly_expenses (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        expense_month DATE    NOT NULL,
        category      TEXT    NOT NULL,
        company       TEXT    NOT NULL,
        amount_ugx    REAL    NOT NULL DEFAULT 0,
        description   TEXT,
        created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """
    with engine.connect() as conn:
        for stmt in ddl.strip().split(";"):
            s = stmt.strip()
            if s:
                conn.execute(text(s))
        conn.commit()


# ════════════════════════════════════════════════════════════════════════════
# 3. DATA ACCESS HELPERS
# ════════════════════════════════════════════════════════════════════════════

def load_table(engine, table: str) -> pd.DataFrame:
    """Load an entire table into a DataFrame."""
    with engine.connect() as conn:
        return pd.read_sql(f"SELECT * FROM {table} ORDER BY id", conn)


def load_revenue(engine) -> pd.DataFrame:
    """Load monthly revenue with parsed date column."""
    df = load_table(engine, "monthly_revenue")
    if not df.empty:
        df["revenue_month"] = pd.to_datetime(df["revenue_month"])
    return df


def load_expenses(engine) -> pd.DataFrame:
    """Load monthly expenses with parsed date column."""
    df = load_table(engine, "monthly_expenses")
    if not df.empty:
        df["expense_month"] = pd.to_datetime(df["expense_month"])
    return df


def load_farm(engine) -> pd.DataFrame:
    df = load_table(engine, "farm_production")
    if not df.empty:
        df["entry_date"] = pd.to_datetime(df["entry_date"])
        df["revenue"] = df["quantity_kg"] * df["unit_price"]
    return df


def load_meals(engine) -> pd.DataFrame:
    df = load_table(engine, "foundation_meals")
    if not df.empty:
        df["entry_date"] = pd.to_datetime(df["entry_date"])
    return df


# ════════════════════════════════════════════════════════════════════════════
# 4. AUTHENTICATION
# ════════════════════════════════════════════════════════════════════════════

def check_password() -> bool:
    """
    Show a login form and return True only when credentials match.
    Credentials are read from st.secrets (secrets.toml) under [auth].
    Falls back to environment variables for local dev without secrets.
    """
    # Retrieve credentials from secrets or env
    try:
        valid_user = st.secrets["auth"]["username"]
        valid_pass = st.secrets["auth"]["password"]
    except (KeyError, FileNotFoundError):
        # Fallback for local development
        valid_user = os.environ.get("KG_USERNAME", "admin")
        valid_pass = os.environ.get("KG_PASSWORD", "kampglobal2024")

    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False

    if st.session_state["authenticated"]:
        return True

    # ── Login UI ─────────────────────────────────────────────────────────
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.image("https://via.placeholder.com/300x80?text=KampGlobal", width=300)
        st.markdown("## 🔐 KampGlobal Login")
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign In", use_container_width=True)

        if submitted:
            if username == valid_user and password == valid_pass:
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("❌ Invalid username or password.")

    return False


# ════════════════════════════════════════════════════════════════════════════
# 5. FORMATTING HELPERS
# ════════════════════════════════════════════════════════════════════════════

def fmt_ugx(val: float) -> str:
    """Format a number as UGX with thousands separator."""
    return f"UGX {val:,.0f}"


def fmt_m(val: float) -> str:
    """Format millions with 1 decimal place."""
    return f"UGX {val/1_000_000:.1f}M"


def delta_color(val: float) -> str:
    return "normal" if val >= 0 else "inverse"


# ════════════════════════════════════════════════════════════════════════════
# 6. PDF GENERATION  –  Quarterly P&L Report
# ════════════════════════════════════════════════════════════════════════════

def build_pnl_pdf(engine, quarter: str) -> bytes:
    """
    Generate a quarterly P&L PDF using ReportLab Platypus.
    Returns the PDF as raw bytes for Streamlit download.

    quarter: e.g. "Q1 2024"
    """
    # ── Parse quarter date range ──────────────────────────────────────────
    q_map = {"Q1": (1, 3), "Q2": (4, 6), "Q3": (7, 9), "Q4": (10, 12)}
    parts   = quarter.split()
    q_label = parts[0]          # e.g. "Q1"
    year    = int(parts[1])     # e.g. 2024
    m_start, m_end = q_map[q_label]

    # Fetch revenue & expense data for the quarter
    rev_df = load_revenue(engine)
    exp_df = load_expenses(engine)

    if not rev_df.empty:
        rev_q = rev_df[
            (rev_df["revenue_month"].dt.year == year) &
            (rev_df["revenue_month"].dt.month >= m_start) &
            (rev_df["revenue_month"].dt.month <= m_end)
        ]
    else:
        rev_q = pd.DataFrame(columns=["company", "amount_ugx", "revenue_month"])

    if not exp_df.empty:
        exp_q = exp_df[
            (exp_df["expense_month"].dt.year == year) &
            (exp_df["expense_month"].dt.month >= m_start) &
            (exp_df["expense_month"].dt.month <= m_end)
        ]
    else:
        exp_q = pd.DataFrame(columns=["company", "category", "amount_ugx", "expense_month"])

    total_revenue = rev_q["amount_ugx"].sum() if not rev_q.empty else 0
    total_expense = exp_q["amount_ugx"].sum() if not exp_q.empty else 0
    net_profit    = total_revenue - total_expense
    margin_pct    = (net_profit / total_revenue * 100) if total_revenue > 0 else 0

    # ── Build PDF in memory ───────────────────────────────────────────────
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )

    styles  = getSampleStyleSheet()
    story   = []

    # Custom styles
    title_style = ParagraphStyle(
        "KGTitle",
        parent=styles["Title"],
        fontSize=20,
        textColor=colors.HexColor(KAMPGLOBAL_GREEN),
        spaceAfter=6,
    )
    h1_style = ParagraphStyle(
        "KGH1",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.HexColor(KAMPGLOBAL_GREEN),
        spaceBefore=14,
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "KGH2",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor(KAMPGLOBAL_BLUE),
        spaceBefore=10,
        spaceAfter=4,
    )
    normal = styles["Normal"]
    small  = ParagraphStyle("Small", parent=normal, fontSize=8)

    def divider():
        return HRFlowable(width="100%", thickness=1, color=colors.HexColor(KAMPGLOBAL_GREEN), spaceAfter=6)

    def tbl_style(header_color=KAMPGLOBAL_GREEN):
        return TableStyle([
            ("BACKGROUND",  (0, 0), (-1, 0), colors.HexColor(header_color)),
            ("TEXTCOLOR",   (0, 0), (-1, 0), colors.white),
            ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",    (0, 0), (-1, 0), 9),
            ("ALIGN",       (0, 0), (-1, 0), "CENTER"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.HexColor("#F5F5F5"), colors.white]),
            ("FONTSIZE",    (0, 1), (-1, -1), 8),
            ("ALIGN",       (1, 1), (-1, -1), "RIGHT"),
            ("GRID",        (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
            ("TOPPADDING",  (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ])

    # ── PAGE 1: Cover ─────────────────────────────────────────────────────
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("KampGlobal Ltd.", title_style))
    story.append(Paragraph(
        f"Profit & Loss Report — {quarter}",
        ParagraphStyle("Sub", parent=styles["Heading2"], fontSize=16,
                       textColor=colors.HexColor(KAMPGLOBAL_GOLD), spaceAfter=4)
    ))
    story.append(divider())
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph(
        f"Period: {q_label} {year} &nbsp;&nbsp;|&nbsp;&nbsp; "
        f"Generated: {datetime.now().strftime('%d %b %Y %H:%M')}",
        normal
    ))
    story.append(Spacer(1, 0.4 * inch))

    # Summary box
    summary_data = [
        ["Metric", "Amount (UGX)"],
        ["Total Revenue",  f"{total_revenue:,.0f}"],
        ["Total Expenses", f"{total_expense:,.0f}"],
        ["Net Profit / (Loss)", f"{net_profit:,.0f}"],
        ["Net Margin", f"{margin_pct:.1f}%"],
    ]
    t = Table(summary_data, colWidths=[3 * inch, 3 * inch])
    t.setStyle(tbl_style())
    if net_profit < 0:
        t.setStyle(TableStyle([("TEXTCOLOR", (1, 4), (1, 4), colors.red)]))
    story.append(t)
    story.append(PageBreak())

    # ── PAGE 2: Revenue by Company ────────────────────────────────────────
    story.append(Paragraph("Revenue Breakdown by Company", h1_style))
    story.append(divider())

    if not rev_q.empty:
        rev_by_co = (
            rev_q.groupby("company")["amount_ugx"]
            .sum()
            .reset_index()
            .sort_values("amount_ugx", ascending=False)
        )
        rev_data = [["Company", "Revenue (UGX)", "% of Total"]]
        for _, row in rev_by_co.iterrows():
            pct = (row["amount_ugx"] / total_revenue * 100) if total_revenue > 0 else 0
            rev_data.append([
                row["company"],
                f"{row['amount_ugx']:,.0f}",
                f"{pct:.1f}%"
            ])
        rev_data.append(["TOTAL", f"{total_revenue:,.0f}", "100.0%"])
        t2 = Table(rev_data, colWidths=[2.5 * inch, 2.5 * inch, 1.5 * inch])
        t2.setStyle(tbl_style())
        t2.setStyle(TableStyle([
            ("FONTNAME", (0, len(rev_data) - 1), (-1, len(rev_data) - 1), "Helvetica-Bold"),
            ("BACKGROUND", (0, len(rev_data) - 1), (-1, len(rev_data) - 1),
             colors.HexColor("#E8F5E9")),
        ]))
        story.append(t2)
    else:
        story.append(Paragraph("No revenue data recorded for this quarter.", normal))

    story.append(Spacer(1, 0.3 * inch))

    # Monthly revenue breakdown
    if not rev_q.empty:
        story.append(Paragraph("Monthly Revenue Detail", h2_style))
        rev_monthly = (
            rev_q.groupby(["revenue_month", "company"])["amount_ugx"]
            .sum()
            .reset_index()
        )
        rev_monthly["month_label"] = rev_monthly["revenue_month"].dt.strftime("%b %Y")
        pivot = rev_monthly.pivot_table(
            index="company", columns="month_label", values="amount_ugx", aggfunc="sum", fill_value=0
        )
        month_cols = sorted(pivot.columns.tolist())
        header = ["Company"] + month_cols + ["Quarter Total"]
        rows   = [header]
        for co, row_data in pivot.iterrows():
            vals   = [f"{row_data.get(m, 0):,.0f}" for m in month_cols]
            total  = f"{sum(row_data.get(m, 0) for m in month_cols):,.0f}"
            rows.append([co] + vals + [total])
        col_w = [1.8 * inch] + [1.0 * inch] * len(month_cols) + [1.2 * inch]
        t3 = Table(rows, colWidths=col_w)
        t3.setStyle(tbl_style())
        story.append(t3)

    story.append(PageBreak())

    # ── PAGE 3: Expense Breakdown ─────────────────────────────────────────
    story.append(Paragraph("Expense Breakdown", h1_style))
    story.append(divider())

    if not exp_q.empty:
        # By category
        exp_by_cat = (
            exp_q.groupby("category")["amount_ugx"]
            .sum()
            .reset_index()
            .sort_values("amount_ugx", ascending=False)
        )
        exp_data = [["Category", "Amount (UGX)", "% of Total Expenses"]]
        for _, row in exp_by_cat.iterrows():
            pct = (row["amount_ugx"] / total_expense * 100) if total_expense > 0 else 0
            exp_data.append([
                row["category"],
                f"{row['amount_ugx']:,.0f}",
                f"{pct:.1f}%"
            ])
        exp_data.append(["TOTAL", f"{total_expense:,.0f}", "100.0%"])
        t4 = Table(exp_data, colWidths=[2.5 * inch, 2.5 * inch, 1.5 * inch])
        t4.setStyle(tbl_style(header_color=KAMPGLOBAL_BLUE))
        t4.setStyle(TableStyle([
            ("FONTNAME", (0, len(exp_data) - 1), (-1, len(exp_data) - 1), "Helvetica-Bold"),
            ("BACKGROUND", (0, len(exp_data) - 1), (-1, len(exp_data) - 1),
             colors.HexColor("#E3F2FD")),
        ]))
        story.append(t4)
        story.append(Spacer(1, 0.3 * inch))

        # By company
        story.append(Paragraph("Expenses by Company", h2_style))
        exp_by_co = (
            exp_q.groupby("company")["amount_ugx"]
            .sum()
            .reset_index()
            .sort_values("amount_ugx", ascending=False)
        )
        exp_co_data = [["Company", "Expenses (UGX)"]]
        for _, row in exp_by_co.iterrows():
            exp_co_data.append([row["company"], f"{row['amount_ugx']:,.0f}"])
        t5 = Table(exp_co_data, colWidths=[3 * inch, 3 * inch])
        t5.setStyle(tbl_style(header_color=KAMPGLOBAL_BLUE))
        story.append(t5)
    else:
        story.append(Paragraph("No expense data recorded for this quarter.", normal))

    story.append(PageBreak())

    # ── PAGE 4: P&L Summary ───────────────────────────────────────────────
    story.append(Paragraph("Profit & Loss Summary", h1_style))
    story.append(divider())

    # By company if data exists
    if not rev_q.empty or not exp_q.empty:
        companies = set()
        if not rev_q.empty:
            companies.update(rev_q["company"].unique())
        if not exp_q.empty:
            companies.update(exp_q["company"].unique())

        co_rows = [["Company", "Revenue", "Expenses", "Net Profit", "Margin %"]]
        for co in sorted(companies):
            co_rev = rev_q[rev_q["company"] == co]["amount_ugx"].sum() if not rev_q.empty else 0
            co_exp = exp_q[exp_q["company"] == co]["amount_ugx"].sum() if not exp_q.empty else 0
            co_net = co_rev - co_exp
            co_pct = (co_net / co_rev * 100) if co_rev > 0 else 0
            co_rows.append([
                co,
                f"{co_rev:,.0f}",
                f"{co_exp:,.0f}",
                f"{co_net:,.0f}",
                f"{co_pct:.1f}%"
            ])
        co_rows.append([
            "TOTAL",
            f"{total_revenue:,.0f}",
            f"{total_expense:,.0f}",
            f"{net_profit:,.0f}",
            f"{margin_pct:.1f}%"
        ])
        t6 = Table(co_rows, colWidths=[1.5*inch, 1.5*inch, 1.5*inch, 1.5*inch, 0.8*inch])
        t6.setStyle(tbl_style())
        story.append(t6)

    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph(
        f"This report was auto-generated by the KampGlobal Dashboard on "
        f"{datetime.now().strftime('%d %B %Y')}. "
        "All figures are in Uganda Shillings (UGX).",
        small
    ))

    # ── Build ─────────────────────────────────────────────────────────────
    doc.build(story)
    buf.seek(0)
    return buf.read()


# ════════════════════════════════════════════════════════════════════════════
# 7. CHART HELPERS
# ════════════════════════════════════════════════════════════════════════════

def revenue_trend_chart(df: pd.DataFrame):
    """Line chart: total monthly revenue vs targets."""
    if df.empty:
        return None
    monthly = (
        df.groupby("revenue_month")["amount_ugx"]
        .sum()
        .reset_index()
        .sort_values("revenue_month")
    )
    fig = px.line(
        monthly, x="revenue_month", y="amount_ugx",
        title="Monthly Revenue Trend (UGX)",
        labels={"revenue_month": "Month", "amount_ugx": "Revenue (UGX)"},
        markers=True,
        color_discrete_sequence=[KAMPGLOBAL_GREEN],
    )
    fig.update_layout(plot_bgcolor="white", hovermode="x unified")
    return fig


def revenue_by_company_bar(df: pd.DataFrame):
    """Stacked bar: monthly revenue by company."""
    if df.empty:
        return None
    monthly = (
        df.groupby(["revenue_month", "company"])["amount_ugx"]
        .sum()
        .reset_index()
    )
    color_map = {co: COMPANY_COLORS.get(co, "#888888") for co in monthly["company"].unique()}
    fig = px.bar(
        monthly,
        x="revenue_month", y="amount_ugx", color="company",
        title="Monthly Revenue by Company (Stacked)",
        labels={"revenue_month": "Month", "amount_ugx": "Revenue (UGX)", "company": "Company"},
        color_discrete_map=color_map,
        barmode="stack",
    )
    fig.update_layout(plot_bgcolor="white")
    return fig


def expense_donut(df: pd.DataFrame):
    """Donut chart: expense split by category."""
    if df.empty:
        return None
    by_cat = df.groupby("category")["amount_ugx"].sum().reset_index()
    fig = px.pie(
        by_cat, names="category", values="amount_ugx",
        title="Expense Breakdown by Category",
        hole=0.45,
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig.update_traces(textinfo="percent+label")
    return fig


def farm_production_chart(df: pd.DataFrame):
    """Bar chart: farm production by crop."""
    if df.empty:
        return None
    by_crop = df.groupby("crop_name")["quantity_kg"].sum().reset_index().sort_values("quantity_kg", ascending=False)
    fig = px.bar(
        by_crop, x="crop_name", y="quantity_kg",
        title="Total Farm Production by Crop (kg)",
        labels={"crop_name": "Crop", "quantity_kg": "Quantity (kg)"},
        color_discrete_sequence=[KAMPGLOBAL_GREEN],
    )
    fig.update_layout(plot_bgcolor="white")
    return fig


def meals_trend_chart(df: pd.DataFrame):
    """Area chart: beneficiaries served over time."""
    if df.empty:
        return None
    df2 = df.copy()
    df2["month"] = df2["entry_date"].dt.to_period("M").dt.to_timestamp()
    monthly = df2.groupby("month")["beneficiaries"].sum().reset_index()
    fig = px.area(
        monthly, x="month", y="beneficiaries",
        title="Monthly Beneficiaries Served",
        labels={"month": "Month", "beneficiaries": "Beneficiaries"},
        color_discrete_sequence=[KAMPGLOBAL_GOLD],
    )
    fig.update_layout(plot_bgcolor="white")
    return fig


def profit_waterfall(total_rev, total_exp, net_profit):
    """Waterfall chart: revenue → expenses → profit."""
    fig = go.Figure(go.Waterfall(
        name="P&L",
        orientation="v",
        measure=["absolute", "relative", "total"],
        x=["Total Revenue", "Total Expenses", "Net Profit"],
        y=[total_rev, -total_exp, None],
        connector={"line": {"color": "rgb(63, 63, 63)"}},
        increasing={"marker": {"color": KAMPGLOBAL_GREEN}},
        decreasing={"marker": {"color": "#D32F2F"}},
        totals={"marker": {"color": KAMPGLOBAL_BLUE}},
        text=[fmt_ugx(total_rev), fmt_ugx(-total_exp), fmt_ugx(net_profit)],
        textposition="outside",
    ))
    fig.update_layout(
        title="Profit & Loss Waterfall (All Time)",
        plot_bgcolor="white",
        showlegend=False,
    )
    return fig


# ════════════════════════════════════════════════════════════════════════════
# 8. PAGE: Executive KPI Summary (Page 1)
# ════════════════════════════════════════════════════════════════════════════

def page_executive_summary(engine):
    st.title("📊 Executive KPI Summary")
    st.caption("High-level performance metrics across all KampGlobal subsidiaries.")

    rev_df  = load_revenue(engine)
    exp_df  = load_expenses(engine)
    farm_df = load_farm(engine)
    meal_df = load_meals(engine)

    total_rev = rev_df["amount_ugx"].sum() if not rev_df.empty else 0
    total_exp = exp_df["amount_ugx"].sum() if not exp_df.empty else 0
    net_profit = total_rev - total_exp
    margin_pct = (net_profit / total_rev * 100) if total_rev > 0 else 0
    total_beneficiaries = meal_df["beneficiaries"].sum() if not meal_df.empty else 0
    total_farm_kg = farm_df["quantity_kg"].sum() if not farm_df.empty else 0

    # ── KPI cards ─────────────────────────────────────────────────────────
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Revenue (All Time)", fmt_m(total_rev))
    k2.metric("Total Expenses (All Time)", fmt_m(total_exp))
    k3.metric("Net Profit / (Loss)", fmt_m(net_profit),
              delta=f"{margin_pct:.1f}% margin")
    k4.metric("Beneficiaries Served", f"{total_beneficiaries:,}")

    st.divider()

    k5, k6 = st.columns(2)
    k5.metric("Total Farm Production", f"{total_farm_kg:,.0f} kg")

    # Most recent month revenue
    if not rev_df.empty:
        latest_month = rev_df["revenue_month"].max()
        latest_rev   = rev_df[rev_df["revenue_month"] == latest_month]["amount_ugx"].sum()
        k6.metric(f"Revenue ({latest_month.strftime('%b %Y')})", fmt_ugx(latest_rev))
    else:
        k6.metric("Revenue (Latest Month)", "No data")

    st.divider()
    st.subheader("Revenue vs Business Targets")

    # Show progress against milestone targets
    milestone_months = [3, 6, 12, 18, 24]
    cols = st.columns(len(milestone_months))
    for i, mo in enumerate(milestone_months):
        target = REVENUE_TARGETS[mo] * 1_000_000  # convert M to units
        if not rev_df.empty and len(rev_df["revenue_month"].unique()) >= mo:
            achieved = rev_df.sort_values("revenue_month").groupby("revenue_month")["amount_ugx"].sum().cumsum()
            at_month  = achieved.iloc[mo - 1] if len(achieved) >= mo else achieved.iloc[-1]
        else:
            at_month = total_rev

        pct = min((at_month / target * 100), 100) if target > 0 else 0
        cols[i].metric(
            f"Month {mo} Target",
            fmt_m(target),
            delta=f"{pct:.0f}% achieved",
        )

    st.divider()
    st.subheader("Revenue Trend")
    fig = revenue_trend_chart(rev_df)
    if fig:
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No revenue data yet. Add data via the Data Entry page.")


# ════════════════════════════════════════════════════════════════════════════
# 9. PAGE: Farm Operations Analytics (Page 2)
# ════════════════════════════════════════════════════════════════════════════

def page_farm_operations(engine):
    st.title("🌱 Farm Operations Analytics")
    st.caption("KampFarm production and revenue tracking.")

    df = load_farm(engine)

    if df.empty:
        st.warning("No farm production data found. Please add entries on the Data Entry page.")
        return

    # ── KPIs ──────────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Production",   f"{df['quantity_kg'].sum():,.0f} kg")
    c2.metric("Total Farm Revenue", fmt_ugx(df["revenue"].sum()))
    c3.metric("Unique Crops",       df["crop_name"].nunique())
    c4.metric("Production Records", len(df))

    st.divider()

    # ── Charts ────────────────────────────────────────────────────────────
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(farm_production_chart(df), use_container_width=True)

    with col_b:
        # Revenue by crop
        rev_crop = df.groupby("crop_name")["revenue"].sum().reset_index().sort_values("revenue", ascending=False)
        fig2 = px.bar(
            rev_crop, x="crop_name", y="revenue",
            title="Farm Revenue by Crop (UGX)",
            color="crop_name",
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        fig2.update_layout(showlegend=False, plot_bgcolor="white")
        st.plotly_chart(fig2, use_container_width=True)

    # Monthly trend
    df2 = df.copy()
    df2["month"] = df2["entry_date"].dt.to_period("M").dt.to_timestamp()
    monthly = df2.groupby("month")[["quantity_kg", "revenue"]].sum().reset_index()
    fig3 = make_subplots(specs=[[{"secondary_y": True}]])
    fig3.add_trace(go.Bar(x=monthly["month"], y=monthly["quantity_kg"], name="Qty (kg)",
                          marker_color=KAMPGLOBAL_GREEN), secondary_y=False)
    fig3.add_trace(go.Scatter(x=monthly["month"], y=monthly["revenue"], name="Revenue (UGX)",
                              mode="lines+markers", line=dict(color=KAMPGLOBAL_GOLD, width=2)),
                   secondary_y=True)
    fig3.update_layout(title="Monthly Farm Production & Revenue", plot_bgcolor="white",
                       hovermode="x unified")
    fig3.update_yaxes(title_text="Quantity (kg)", secondary_y=False)
    fig3.update_yaxes(title_text="Revenue (UGX)", secondary_y=True)
    st.plotly_chart(fig3, use_container_width=True)

    # Raw data table
    with st.expander("📋 View Raw Farm Data"):
        st.dataframe(
            df[["entry_date", "crop_name", "quantity_kg", "unit_price", "revenue", "notes"]],
            use_container_width=True
        )


# ════════════════════════════════════════════════════════════════════════════
# 10. PAGE: Foundation Analytics (Page 3)
# ════════════════════════════════════════════════════════════════════════════

def page_foundation_analytics(engine):
    st.title("🍽️ Foundation Analytics")
    st.caption("KampFoundation — meals and beneficiary impact tracking.")

    df = load_meals(engine)

    if df.empty:
        st.warning("No foundation meals data found. Please add entries on the Data Entry page.")
        return

    # ── KPIs ──────────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Beneficiaries",  f"{df['beneficiaries'].sum():,}")
    c2.metric("Meal Sessions Logged", len(df))
    c3.metric("Meal Types",           df["meal_type"].nunique())
    c4.metric("Locations Covered",    df["location"].nunique() if "location" in df.columns else "N/A")

    st.divider()

    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(meals_trend_chart(df), use_container_width=True)

    with col_b:
        # Beneficiaries by meal type
        by_type = df.groupby("meal_type")["beneficiaries"].sum().reset_index()
        fig2 = px.pie(by_type, names="meal_type", values="beneficiaries",
                      title="Beneficiaries by Meal Type", hole=0.4,
                      color_discrete_sequence=px.colors.qualitative.Pastel)
        st.plotly_chart(fig2, use_container_width=True)

    # Location heatmap (bar)
    if "location" in df.columns:
        by_loc = df.groupby("location")["beneficiaries"].sum().reset_index().sort_values("beneficiaries", ascending=True)
        fig3 = px.bar(by_loc, x="beneficiaries", y="location", orientation="h",
                      title="Beneficiaries by Location",
                      color="beneficiaries",
                      color_continuous_scale="Greens")
        fig3.update_layout(plot_bgcolor="white", showlegend=False)
        st.plotly_chart(fig3, use_container_width=True)

    with st.expander("📋 View Raw Meals Data"):
        st.dataframe(df, use_container_width=True)


# ════════════════════════════════════════════════════════════════════════════
# 11. PAGE: Financial Overview (Page 4)
# ════════════════════════════════════════════════════════════════════════════

def page_financial_overview(engine):
    st.title("💰 Financial Overview")
    st.caption("Revenue, expenses, and profitability across all subsidiaries.")

    rev_df = load_revenue(engine)
    exp_df = load_expenses(engine)

    total_rev  = rev_df["amount_ugx"].sum() if not rev_df.empty else 0
    total_exp  = exp_df["amount_ugx"].sum() if not exp_df.empty else 0
    net_profit = total_rev - total_exp
    margin     = (net_profit / total_rev * 100) if total_rev > 0 else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Revenue",  fmt_ugx(total_rev))
    c2.metric("Total Expenses", fmt_ugx(total_exp))
    c3.metric("Net Profit",     fmt_ugx(net_profit))
    c4.metric("Net Margin",     f"{margin:.1f}%")

    st.divider()

    # ── Waterfall ─────────────────────────────────────────────────────────
    st.plotly_chart(profit_waterfall(total_rev, total_exp, net_profit), use_container_width=True)

    st.divider()
    col_a, col_b = st.columns(2)

    with col_a:
        fig = revenue_by_company_bar(rev_df)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No revenue data yet.")

    with col_b:
        fig2 = expense_donut(exp_df)
        if fig2:
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No expense data yet.")

    st.divider()

    # ── Quarterly P&L PDF Export ──────────────────────────────────────────
    st.subheader("📄 Export Quarterly P&L Report (PDF)")

    # Build list of quarters present in revenue data
    quarters_available = []
    if not rev_df.empty:
        for _, row in rev_df.iterrows():
            mo = row["revenue_month"]
            q  = f"Q{(mo.month - 1) // 3 + 1} {mo.year}"
            if q not in quarters_available:
                quarters_available.append(q)
    if not quarters_available:
        # Default options
        quarters_available = [f"Q{q} {y}" for y in [2024, 2025] for q in [1, 2, 3, 4]]

    selected_q = st.selectbox("Select Quarter", sorted(set(quarters_available)))

    if st.button("🖨️ Generate PDF Report", type="primary"):
        with st.spinner("Building PDF…"):
            pdf_bytes = build_pnl_pdf(engine, selected_q)
        fname = f"KampGlobal_PnL_{selected_q.replace(' ', '_')}.pdf"
        st.download_button(
            label=f"⬇️ Download {fname}",
            data=pdf_bytes,
            file_name=fname,
            mime="application/pdf",
        )
        st.success("PDF ready! Click the download button above.")

    with st.expander("📋 Revenue Detail Table"):
        if not rev_df.empty:
            st.dataframe(rev_df.sort_values("revenue_month", ascending=False), use_container_width=True)
        else:
            st.info("No revenue data.")

    with st.expander("📋 Expense Detail Table"):
        if not exp_df.empty:
            st.dataframe(exp_df.sort_values("expense_month", ascending=False), use_container_width=True)
        else:
            st.info("No expense data.")


# ════════════════════════════════════════════════════════════════════════════
# 12. PAGE: Data Entry Forms (Page 5)
# ════════════════════════════════════════════════════════════════════════════

COMPANIES = ["KampFarm", "KampBuild", "KampTech", "KampFoundation", "KampLogistics", "KampMedia"]
EXPENSE_CATEGORIES = ["Salaries", "Raw Materials", "Rent/Utilities", "Transport/Logistics",
                      "Marketing", "Equipment", "Maintenance", "Administration", "Other"]
MEAL_TYPES = ["Breakfast", "Lunch", "Dinner", "Snack", "Special Event"]
CROPS = ["Maize", "Beans", "Tomatoes", "Onions", "Cabbage", "Cassava",
         "Sorghum", "Groundnuts", "Potatoes", "Other"]


def page_data_entry(engine):
    st.title("📝 Data Entry Forms")
    st.caption("Add production records, meals served, revenue, and expenses. All entries are timestamped.")

    tab1, tab2, tab3, tab4 = st.tabs([
        "🌿 Farm Production",
        "🍛 Foundation Meals",
        "💵 Monthly Revenue",
        "📉 Monthly Expenses"
    ])

    # ── Tab 1: Farm Production ────────────────────────────────────────────
    with tab1:
        st.subheader("Add Daily Farm Production Record")
        with st.form("farm_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            entry_date  = col1.date_input("Production Date", value=date.today())
            crop_name   = col2.selectbox("Crop", CROPS)
            if crop_name == "Other":
                crop_name = st.text_input("Specify Crop Name")
            col3, col4 = st.columns(2)
            quantity_kg = col3.number_input("Quantity Harvested (kg)", min_value=0.0, step=0.5)
            unit_price  = col4.number_input("Unit Price (UGX/kg)", min_value=0.0, step=100.0)
            notes       = st.text_area("Notes (optional)")
            submitted   = st.form_submit_button("✅ Save Farm Record", type="primary")

        if submitted:
            if quantity_kg <= 0:
                st.error("Quantity must be greater than 0.")
            else:
                with engine.connect() as conn:
                    conn.execute(text("""
                        INSERT INTO farm_production (entry_date, crop_name, quantity_kg, unit_price, notes)
                        VALUES (:d, :c, :q, :p, :n)
                    """), {"d": str(entry_date), "c": crop_name, "q": quantity_kg, "p": unit_price, "n": notes})
                    conn.commit()
                st.success(f"✅ Farm record saved: {quantity_kg} kg of {crop_name} on {entry_date}")

    # ── Tab 2: Foundation Meals ───────────────────────────────────────────
    with tab2:
        st.subheader("Add Foundation Meals Served Record")
        with st.form("meals_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            entry_date    = col1.date_input("Date Served", value=date.today())
            meal_type     = col2.selectbox("Meal Type", MEAL_TYPES)
            col3, col4 = st.columns(2)
            beneficiaries = col3.number_input("Number of Beneficiaries", min_value=0, step=1)
            location      = col4.text_input("Location / Site")
            notes         = st.text_area("Notes (optional)")
            submitted     = st.form_submit_button("✅ Save Meals Record", type="primary")

        if submitted:
            if beneficiaries <= 0:
                st.error("Beneficiaries must be greater than 0.")
            else:
                with engine.connect() as conn:
                    conn.execute(text("""
                        INSERT INTO foundation_meals (entry_date, meal_type, beneficiaries, location, notes)
                        VALUES (:d, :m, :b, :l, :n)
                    """), {"d": str(entry_date), "m": meal_type, "b": beneficiaries, "l": location, "n": notes})
                    conn.commit()
                st.success(f"✅ Meals record saved: {beneficiaries} beneficiaries ({meal_type}) at {location}")

    # ── Tab 3: Monthly Revenue ────────────────────────────────────────────
    with tab3:
        st.subheader("Add Monthly Revenue Entry")
        with st.form("revenue_form", clear_on_submit=True):
            col1, col2, col3 = st.columns(3)
            rev_year   = col1.selectbox("Year",  list(range(2023, 2028)), index=1)
            rev_month  = col2.selectbox("Month", list(range(1, 13)), format_func=lambda m: date(2000, m, 1).strftime("%B"))
            company    = col3.selectbox("Company", COMPANIES)
            amount     = st.number_input("Revenue Amount (UGX)", min_value=0.0, step=10_000.0)
            notes      = st.text_area("Notes (optional)")
            submitted  = st.form_submit_button("✅ Save Revenue Entry", type="primary")

        if submitted:
            if amount <= 0:
                st.error("Amount must be greater than 0.")
            else:
                month_date = f"{rev_year}-{rev_month:02d}-01"
                with engine.connect() as conn:
                    conn.execute(text("""
                        INSERT INTO monthly_revenue (revenue_month, company, amount_ugx, notes)
                        VALUES (:d, :c, :a, :n)
                    """), {"d": month_date, "c": company, "a": amount, "n": notes})
                    conn.commit()
                st.success(f"✅ Revenue saved: {fmt_ugx(amount)} for {company} ({date(rev_year, rev_month, 1).strftime('%B %Y')})")

    # ── Tab 4: Monthly Expenses ───────────────────────────────────────────
    with tab4:
        st.subheader("Add Monthly Expense Entry")
        with st.form("expense_form", clear_on_submit=True):
            col1, col2, col3 = st.columns(3)
            exp_year   = col1.selectbox("Year",  list(range(2023, 2028)), index=1)
            exp_month  = col2.selectbox("Month", list(range(1, 13)), format_func=lambda m: date(2000, m, 1).strftime("%B"))
            company    = col3.selectbox("Company", COMPANIES)
            col4, col5 = st.columns(2)
            category   = col4.selectbox("Expense Category", EXPENSE_CATEGORIES)
            amount     = col5.number_input("Expense Amount (UGX)", min_value=0.0, step=10_000.0)
            description = st.text_area("Description (optional)")
            submitted   = st.form_submit_button("✅ Save Expense Entry", type="primary")

        if submitted:
            if amount <= 0:
                st.error("Amount must be greater than 0.")
            else:
                month_date = f"{exp_year}-{exp_month:02d}-01"
                with engine.connect() as conn:
                    conn.execute(text("""
                        INSERT INTO monthly_expenses (expense_month, category, company, amount_ugx, description)
                        VALUES (:d, :cat, :c, :a, :desc)
                    """), {"d": month_date, "cat": category, "c": company, "a": amount, "desc": description})
                    conn.commit()
                st.success(f"✅ Expense saved: {fmt_ugx(amount)} ({category}) for {company}")


# ════════════════════════════════════════════════════════════════════════════
# 13. MAIN APP ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════

def main():
    st.set_page_config(
        page_title=PAGE_TITLE,
        page_icon="🌍",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # ── Authentication gate ────────────────────────────────────────────────
    if not check_password():
        st.stop()

    # ── DB init ───────────────────────────────────────────────────────────
    engine = get_engine()
    init_db(engine)

    # ── Sidebar navigation ─────────────────────────────────────────────────
    with st.sidebar:
        st.image("https://via.placeholder.com/200x60?text=KampGlobal", width=200)
        st.markdown("---")
        st.markdown("### Navigation")
        page = st.radio(
            "Go to page",
            options=[
                "📊 Executive Summary",
                "🌱 Farm Operations",
                "🍽️ Foundation Analytics",
                "💰 Financial Overview",
                "📝 Data Entry",
            ],
            label_visibility="collapsed",
        )
        st.markdown("---")
        st.caption(f"Logged in as **admin**")
        if st.button("🚪 Log Out"):
            st.session_state["authenticated"] = False
            st.rerun()
        st.caption(f"v1.0 · {datetime.now().strftime('%d %b %Y')}")

    # ── Page routing ──────────────────────────────────────────────────────
    if page == "📊 Executive Summary":
        page_executive_summary(engine)
    elif page == "🌱 Farm Operations":
        page_farm_operations(engine)
    elif page == "🍽️ Foundation Analytics":
        page_foundation_analytics(engine)
    elif page == "💰 Financial Overview":
        page_financial_overview(engine)
    elif page == "📝 Data Entry":
        page_data_entry(engine)


if __name__ == "__main__":
    main()
