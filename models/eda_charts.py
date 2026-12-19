"""Day 2: compute headline findings and save charts.

Run from the project root:
    python models/eda_charts.py
Outputs: reports/figures/*.png and reports/findings.md
"""
import matplotlib

matplotlib.use("Agg")  # save charts to files, no window needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sqlalchemy import text

from db import ROOT, get_engine

FIG_DIR = ROOT / "reports" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
engine = get_engine()


def q(sql: str) -> pd.DataFrame:
    with engine.connect() as conn:
        df = pd.read_sql_query(text(sql), conn)
    for col in df.columns:  # NUMERIC columns arrive as Decimal -> convert
        if df[col].dtype == object:
            try:
                df[col] = df[col].astype(float)
            except (TypeError, ValueError):
                pass
    return df


# ---------------------------------------------------------------- data pulls
span = q("SELECT MIN(sale_date) AS first_day, MAX(sale_date) AS last_day FROM daily_sales")
first_day, last_day = pd.to_datetime(span.loc[0, "first_day"]), pd.to_datetime(span.loc[0, "last_day"])

monthly = q("""
    SELECT DATE_TRUNC('month', sale_date)::date AS month, SUM(revenue) AS revenue
    FROM daily_sales GROUP BY 1 ORDER BY 1
""")
monthly["month"] = pd.to_datetime(monthly["month"])

country = q("""
    SELECT c.country, SUM(ii.revenue) AS revenue
    FROM invoice_items ii
    JOIN invoices  i ON i.invoice_no  = ii.invoice_no
    JOIN customers c ON c.customer_id = i.customer_id
    WHERE NOT i.is_cancelled
    GROUP BY c.country ORDER BY revenue DESC
""")

cust = q("""
    SELECT i.customer_id, SUM(ii.revenue) AS revenue
    FROM invoice_items ii JOIN invoices i ON i.invoice_no = ii.invoice_no
    WHERE NOT i.is_cancelled
    GROUP BY i.customer_id ORDER BY revenue DESC
""")

# ------------------------------------------------------------------ findings
total = monthly["revenue"].sum()
m = monthly.set_index("month")["revenue"]


def year_stats(year: int):
    jan_nov = m[(m.index.year == year) & (m.index.month <= 11)].sum()
    sep_nov = m[(m.index.year == year) & (m.index.month.isin([9, 10, 11]))].sum()
    return jan_nov, sep_nov


jn10, sn10 = year_stats(2010)
jn11, sn11 = year_stats(2011)
yoy = 100 * (jn11 - jn10) / jn10

parts = np.array_split(cust["revenue"].to_numpy(), 5)  # quintiles, richest first
quintile_rev = np.array([p.sum() for p in parts])
quintile_share = 100 * quintile_rev / quintile_rev.sum()

uk_share = 100 * country.loc[country["country"] == "United Kingdom", "revenue"].sum() / country["revenue"].sum()

findings = f"""# Day 2 findings (auto-generated)

- Data covers {first_day.date()} to {last_day.date()}; total sales revenue {total:,.0f}.
- Sep-Nov share of Jan-Nov revenue: {100 * sn10 / jn10:.1f}% in 2010 and {100 * sn11 / jn11:.1f}% in 2011 (strong seasonality).
- Year-over-year change, Jan-Nov 2011 vs Jan-Nov 2010: {yoy:+.1f}%.
- Top 20% of customers generate {quintile_share[0]:.1f}% of sales revenue; bottom 60% generate {quintile_share[2:].sum():.1f}%.
- The United Kingdom accounts for {uk_share:.1f}% of sales revenue.
- Note: first/last month may be partial. Check the date range above.
"""
(ROOT / "reports" / "findings.md").write_text(findings)
print(findings)

# -------------------------------------------------------------------- charts
plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False})

# 1. Monthly revenue
fig, ax = plt.subplots(figsize=(10, 4.5))
ax.plot(monthly["month"], monthly["revenue"] / 1e3, marker="o", color="#2563eb")
ax.set_title("Monthly sales revenue (sales only, returns excluded)")
ax.set_ylabel("Revenue (thousands)")
last_month = monthly["month"].iloc[-1]
ax.annotate("partial month", (last_month, monthly["revenue"].iloc[-1] / 1e3),
            textcoords="offset points", xytext=(-40, 15), fontsize=8, color="gray")
ax.grid(alpha=0.3)
fig.autofmt_xdate()
fig.tight_layout()
fig.savefig(FIG_DIR / "monthly_revenue.png")
plt.close(fig)

# 2. Revenue by country (top 8 + the rest)
top = country.head(8).copy()
rest = country["revenue"].iloc[8:].sum()
top = pd.concat([top, pd.DataFrame({"country": ["All others"], "revenue": [rest]})])
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.barh(top["country"][::-1], 100 * top["revenue"][::-1] / country["revenue"].sum(), color="#0d9488")
ax.set_xlabel("% of sales revenue")
ax.set_title("Revenue share by country")
fig.tight_layout()
fig.savefig(FIG_DIR / "revenue_by_country.png")
plt.close(fig)

# 3. Customer quintiles
fig, ax = plt.subplots(figsize=(7, 4.5))
labels = ["Top 20%", "20-40%", "40-60%", "60-80%", "Bottom 20%"]
bars = ax.bar(labels, quintile_share, color="#7c3aed")
ax.bar_label(bars, fmt="%.1f%%")
ax.set_ylabel("% of sales revenue")
ax.set_title("Revenue concentration by customer group")
fig.tight_layout()
fig.savefig(FIG_DIR / "customer_quintiles.png")
plt.close(fig)

print(f"Charts saved in {FIG_DIR}")