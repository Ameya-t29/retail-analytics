"""Retail Analytics Platform - Streamlit dashboard.  Run: streamlit run app/streamlit_app.py"""
from datetime import timedelta

import altair as alt
import pandas as pd
import streamlit as st

import assistant
import style
from common import query
from style import BLUE, INK, SEGMENT_COLORS, SLATE, card, show

style.force_light_theme()
st.set_page_config(page_title="Retail Analytics Platform", page_icon="📈", layout="wide")
style.inject()

PALETTE = ["#2563EB", "#0EA5E9", "#14B8A6", "#F59E0B", "#8B5CF6", "#EC4899"]


# ------------------------------------------------------------------- helpers
def guarded(script: str):
    """Show a friendly message instead of a crash if the data is not there yet."""
    def deco(fn):
        def wrapper():
            try:
                fn()
            except Exception as e:
                st.info(f"No data yet. Run `python {script}` first.")
                with st.expander("Details"):
                    st.code(str(e))
        wrapper.__name__ = fn.__name__
        return wrapper
    return deco


def gbp(x: float) -> str:
    return f"£{x:,.0f}"


def trend_chart(df: pd.DataFrame, x: str, y: str, label: str = "Revenue", height: int = 320):
    """Single series: blue line, white-bordered markers, soft gradient area, horizontal grid only."""
    d = df[[x, y]].copy()
    d[x] = pd.to_datetime(d[x])
    base = alt.Chart(d).transform_calculate(label=f"'£' + format(datum.{y}, ',.0f')").encode(
        x=alt.X(f"{x}:T", title=None, axis=alt.Axis(format="%b %Y", labelOverlap=True, grid=False)),
        y=alt.Y(f"{y}:Q", title=None, axis=alt.Axis(format="~s", tickCount=5)),
        tooltip=[alt.Tooltip(f"{x}:T", title="Date", format="%d %b %Y"), alt.Tooltip("label:N", title=label)],
    )
    gradient = alt.Gradient(
        gradient="linear", x1=1, x2=1, y1=1, y2=0,
        stops=[alt.GradientStop(color="rgba(37,99,235,0.0)", offset=0),
               alt.GradientStop(color="rgba(37,99,235,0.18)", offset=1)],
    )
    layers = [base.mark_area(color=gradient, line=False), base.mark_line(color=BLUE, strokeWidth=2.5)]
    if len(d) <= 60:
        layers.append(base.mark_point(filled=True, color=BLUE, size=55, stroke="#FFFFFF", strokeWidth=1.8, opacity=1))
    return alt.layer(*layers).properties(height=height).interactive(bind_y=False)


def multi_line(df: pd.DataFrame, x: str, ycols: list, height: int = 340):
    d = df.copy()
    d[x] = pd.to_datetime(d[x])
    long = d.melt(x, ycols, var_name="series", value_name="value")
    colors = [INK if c == "Actual" else PALETTE[i % len(PALETTE)] for i, c in enumerate(ycols)]
    return (
        alt.Chart(long)
        .transform_calculate(label="'£' + format(datum.value, ',.0f')")
        .mark_line(strokeWidth=2.25, point=alt.OverlayMarkDef(filled=True, size=45, stroke="#FFFFFF", strokeWidth=1.5))
        .encode(
            x=alt.X(f"{x}:T", title=None, axis=alt.Axis(format="%d %b", grid=False)),
            y=alt.Y("value:Q", title=None, axis=alt.Axis(format="~s", tickCount=5)),
            color=alt.Color("series:N", scale=alt.Scale(domain=ycols, range=colors),
                            legend=alt.Legend(orient="bottom", title=None)),
            tooltip=[alt.Tooltip(f"{x}:T", title="Week ending", format="%d %b %Y"),
                     alt.Tooltip("series:N", title="Series"), alt.Tooltip("label:N", title="Revenue")],
        )
        .properties(height=height)
        .interactive(bind_y=False)
    )


def hbar(df: pd.DataFrame, y: str, x: str, title: str = "Value", fmt: str = ",.0f", label_fmt: str = ".3~s", height: int = 300):
    base = alt.Chart(df).encode(
        y=alt.Y(f"{y}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220, grid=False)),
        x=alt.X(f"{x}:Q", title=None, axis=alt.Axis(format=label_fmt, tickCount=4)),
        tooltip=[alt.Tooltip(f"{y}:N", title="Name"), alt.Tooltip(f"{x}:Q", title=title, format=fmt)],
    )
    bars = base.mark_bar(color=BLUE, cornerRadiusEnd=4, size=16)
    labels = base.mark_text(align="left", dx=6, color=SLATE, fontSize=11).encode(text=alt.Text(f"{x}:Q", format=label_fmt))
    return (bars + labels).properties(height=height, padding={"right": 36, "left": 4, "top": 4, "bottom": 4})


def kpis(a, b):
    return query(f"""
        SELECT COALESCE(SUM(revenue), 0) AS revenue, COALESCE(SUM(orders), 0) AS orders
        FROM daily_sales WHERE sale_date BETWEEN '{a}' AND '{b}'""").iloc[0]


# ------------------------------------------------------------------ Overview
@guarded("etl/load_data.py")
def page_overview():
    st.title("Overview")
    b = query("SELECT MIN(sale_date) AS a, MAX(sale_date) AS b FROM daily_sales").iloc[0]
    first, last = pd.to_datetime(b["a"]).date(), pd.to_datetime(b["b"]).date()

    with card("filters"):
        c1, c2 = st.columns([3, 1])
        start, end = c1.slider("Date range", min_value=first, max_value=last, value=(first, last),
                               format="YYYY-MM-DD")
        unit = c2.radio("Group by", ["Month", "Week", "Day"], horizontal=True)

    cur = kpis(start, end)
    span = (end - start).days
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span)
    prev = kpis(prev_start, prev_end) if prev_start >= first else None

    def delta(a, b):
        return None if prev is None or not b else f"{100 * (a - b) / b:+.1f}%"

    customers = query(f"""
        SELECT COUNT(DISTINCT customer_id) AS n FROM invoices
        WHERE NOT is_cancelled AND invoice_date::date BETWEEN '{start}' AND '{end}'""").iloc[0]["n"]
    aov = cur["revenue"] / cur["orders"] if cur["orders"] else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Sales revenue", gbp(cur["revenue"]), delta(cur["revenue"], prev["revenue"] if prev is not None else 0))
    m2.metric("Orders", f"{cur['orders']:,.0f}", delta(cur["orders"], prev["orders"] if prev is not None else 0))
    m3.metric("Active customers", f"{customers:,.0f}")
    m4.metric("Avg order value", gbp(aov))
    if prev is not None:
        st.caption("Change compares with the previous period of the same length.")

    trend = query(f"""
        SELECT DATE_TRUNC('{unit.lower()}', sale_date)::date AS period, SUM(revenue) AS revenue
        FROM daily_sales WHERE sale_date BETWEEN '{start}' AND '{end}' GROUP BY 1 ORDER BY 1""")
    with card("trend"):
        st.subheader(f"Revenue by {unit.lower()}")
        if trend.empty:
            st.info("No sales in this range.")
            return
        show(trend_chart(trend, "period", "revenue"))

    left, right = st.columns(2)
    with left, card("countries"):
        st.subheader("Revenue by country")
        n = st.slider("Countries to show", 3, 15, 8)
        country = query(f"""
            SELECT c.country, ROUND(SUM(ii.revenue)) AS revenue
            FROM invoice_items ii JOIN invoices i ON i.invoice_no = ii.invoice_no
            JOIN customers c ON c.customer_id = i.customer_id
            WHERE NOT i.is_cancelled AND i.invoice_date::date BETWEEN '{start}' AND '{end}'
            GROUP BY c.country ORDER BY revenue DESC LIMIT {n}""")
        show(hbar(country, "country", "revenue", "Revenue (£)", height=max(180, 30 * len(country))))
    with right, card("products"):
        st.subheader("Top products")
        prod = query(f"""
            SELECT p.description AS product, SUM(ii.quantity) AS units, ROUND(SUM(ii.revenue)) AS revenue
            FROM invoice_items ii JOIN invoices i ON i.invoice_no = ii.invoice_no
            JOIN products p ON p.stock_code = ii.stock_code
            WHERE NOT i.is_cancelled AND i.invoice_date::date BETWEEN '{start}' AND '{end}'
            GROUP BY p.description ORDER BY revenue DESC LIMIT 10""")
        st.dataframe(
            prod, hide_index=True, width="stretch",
            column_config={
                "product": st.column_config.TextColumn("Product"),
                "units": st.column_config.NumberColumn("Units", format="localized"),
                "revenue": st.column_config.ProgressColumn(
                    "Revenue (£)", format="localized", min_value=0,
                    max_value=float(prod["revenue"].max()) if len(prod) else 1),
            },
        )


# ------------------------------------------------------------------ Forecast
@guarded("models/forecast.py")
def page_forecast():
    st.title("Demand forecast")
    f = query("SELECT week_end, model, kind, forecast, actual FROM forecasts ORDER BY week_end")
    test, future = f[f["kind"] == "test"], f[f["kind"] == "future"]

    models = sorted(test["model"].unique())
    with card("forecast_filters"):
        c1, c2 = st.columns([3, 1])
        picked = c1.multiselect("Models to compare", models, default=models)
        metric = c2.radio("Error metric", ["WAPE", "MAPE"], horizontal=True)

    rows = []
    for model, g in test.dropna(subset=["forecast"]).groupby("model"):
        err = (g["forecast"] - g["actual"]).abs()
        rows.append({"model": model, "WAPE": round(100 * err.sum() / g["actual"].sum(), 1),
                     "MAPE": round(100 * (err / g["actual"]).mean(), 1)})
    scores = pd.DataFrame(rows).sort_values(metric)
    best = scores.iloc[0]
    st.success(f"Best on the last 12 held-out weeks: **{best['model']}** ({metric} {best[metric]}%)")

    left, right = st.columns([2, 3])
    with left, card("forecast_scores"):
        st.subheader("Error by model")
        st.dataframe(scores, hide_index=True, width="stretch",
                     column_config={"model": "Model", "WAPE": st.column_config.NumberColumn("WAPE %", format="%.1f"),
                                    "MAPE": st.column_config.NumberColumn("MAPE %", format="%.1f")})
        st.caption("Lower is better. WAPE = total absolute error / total actual revenue.")
    with right, card("forecast_chart"):
        st.subheader("Forecast vs actual (held-out weeks)")
        chart = test[test["model"].isin(picked)].pivot_table(index="week_end", columns="model", values="forecast")
        chart["Actual"] = test.groupby("week_end")["actual"].first()
        cols = ["Actual"] + [c for c in chart.columns if c != "Actual"]
        show(multi_line(chart.reset_index(), "week_end", cols))

    if not future.empty:
        with card("forecast_future"):
            st.subheader(f"Next weeks ({future['model'].iloc[0]})")
            weeks = st.slider("Weeks ahead", 1, len(future), len(future)) if len(future) > 1 else 1
            fut = future.head(weeks)
            st.metric(f"Expected revenue, next {weeks} weeks", gbp(fut["forecast"].sum()))
            show(trend_chart(fut, "week_end", "forecast", label="Forecast"))


# ----------------------------------------------------------------- Customers
@guarded("models/segmentation.py")
def page_customers():
    st.title("Customer segments")
    seg = query("""
        SELECT segment, COUNT(*) AS customers, ROUND(AVG(recency_days)) AS avg_recency_days,
               ROUND(AVG(frequency), 1) AS avg_orders, ROUND(AVG(monetary)) AS avg_spend,
               ROUND(SUM(monetary)) AS revenue
        FROM customer_segments GROUP BY segment""")
    seg["pct_customers"] = (100 * seg["customers"] / seg["customers"].sum()).round(1)
    seg["pct_revenue"] = (100 * seg["revenue"] / seg["revenue"].sum()).round(1)
    seg = seg.sort_values("revenue", ascending=False)

    with card("segment_filter"):
        choice = st.radio("Segment", ["All"] + list(seg["segment"]), horizontal=True)
    sel = seg if choice == "All" else seg[seg["segment"] == choice]
    n = sel["customers"].sum()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(f"Customers ({sel['pct_customers'].sum():.1f}% of all)", f"{n:,.0f}")
    m2.metric("Share of revenue", f"{sel['pct_revenue'].sum():.1f}%")
    m3.metric("Avg spend", gbp((sel["avg_spend"] * sel["customers"]).sum() / n))
    m4.metric("Avg days since last order", f"{(sel['avg_recency_days'] * sel['customers']).sum() / n:,.0f}")

    left, right = st.columns([2, 3])
    with left, card("segment_share"):
        st.subheader("Customers vs revenue")
        share = seg.melt("segment", ["pct_customers", "pct_revenue"], var_name="measure", value_name="percent")
        share["measure"] = share["measure"].map({"pct_customers": "% of customers", "pct_revenue": "% of revenue"})
        chart = (
            alt.Chart(share).mark_bar(cornerRadiusEnd=3, size=12)
            .encode(y=alt.Y("segment:N", title=None, sort="-x", axis=alt.Axis(grid=False)), x=alt.X("percent:Q", title=None, axis=alt.Axis(format=".0f")),
                    color=alt.Color("measure:N", scale=alt.Scale(domain=["% of customers", "% of revenue"],
                                                                 range=["#CBD5E1", BLUE]),
                                    legend=alt.Legend(orient="bottom", title=None)),
                    yOffset="measure:N",
                    tooltip=[alt.Tooltip("segment:N", title="Segment"), alt.Tooltip("measure:N", title=" "),
                             alt.Tooltip("percent:Q", title="%", format=".1f")])
            .properties(height=300)
        )
        show(chart)
    with right, card("segment_scatter"):
        st.subheader("Frequency vs spend (top 1,500 customers)")
        safe = choice.replace("'", "''")
        where = "" if choice == "All" else f"WHERE segment = '{safe}'"
        pts = query(f"""
            SELECT customer_id, segment, frequency, ROUND(monetary) AS spend, recency_days
            FROM customer_segments {where} ORDER BY monetary DESC LIMIT 1500""")
        scatter = (
            alt.Chart(pts).mark_circle(size=50, opacity=0.65, stroke="#FFFFFF", strokeWidth=0.8)
            .encode(x=alt.X("frequency:Q", scale=alt.Scale(type="log"), title="Orders (log scale)",
                            axis=alt.Axis(grid=False, tickCount=4, format="d")),
                    y=alt.Y("spend:Q", scale=alt.Scale(type="log"), title="Total spend, £ (log scale)",
                            axis=alt.Axis(format="~s", tickCount=3)),
                    color=alt.Color("segment:N", scale=alt.Scale(domain=list(SEGMENT_COLORS), range=list(SEGMENT_COLORS.values())),
                                    legend=alt.Legend(orient="bottom", title=None)),
                    tooltip=[alt.Tooltip("customer_id:N", title="Customer"), alt.Tooltip("segment:N", title="Segment"),
                             alt.Tooltip("frequency:Q", title="Orders"),
                             alt.Tooltip("spend:Q", title="Spend (£)", format=",.0f"),
                             alt.Tooltip("recency_days:Q", title="Days since last order")])
            .properties(height=300).interactive()
        )
        show(scatter)

    with card("customer_lookup"):
        st.subheader("Look up a customer")
        cid = st.text_input("Customer ID", placeholder="e.g. 12347")
        if cid.strip():
            if not cid.strip().isdigit():
                st.warning("Enter digits only.")
            else:
                row = query(f"""
                    SELECT s.customer_id, cu.country, s.segment, s.recency_days, s.frequency,
                           ROUND(s.monetary) AS spend, c.churn_probability, c.risk_band
                    FROM customer_segments s JOIN customers cu USING (customer_id)
                    LEFT JOIN churn_scores c USING (customer_id)
                    WHERE s.customer_id = {int(cid)}""")
                if row.empty:
                    st.warning("No customer with that ID has a sale on record.")
                else:
                    r = row.iloc[0]
                    a, b, c, d = st.columns(4)
                    a.metric("Segment", r["segment"])
                    b.metric("Country", r["country"])
                    c.metric("Total spend", gbp(r["spend"]))
                    d.metric("Days since last order", f"{r['recency_days']:,.0f}")
                    if pd.notna(r["churn_probability"]):
                        st.write(f"Churn risk (next 90 days): **{r['risk_band']}** ({r['churn_probability']:.0%})")
                        st.progress(float(r["churn_probability"]))


# --------------------------------------------------------------------- Churn
@guarded("models/churn.py")
def page_churn():
    st.title("Churn risk")
    st.caption("Risk of no purchase in the 90 days after the last data day.")
    scores = query("""
        SELECT c.customer_id, s.segment, c.churn_probability, c.risk_band,
               s.recency_days, s.frequency, s.monetary AS spend
        FROM churn_scores c JOIN customer_segments s USING (customer_id)""")

    with card("churn_filters"):
        c1, c2 = st.columns([2, 3])
        threshold = c1.slider("Risk threshold", 0.0, 1.0, 0.7, 0.05)
        all_segs = sorted(scores["segment"].unique())
        segs = c2.multiselect("Segments", all_segs, default=all_segs)
    pool = scores[scores["segment"].isin(segs)]
    risky = pool[pool["churn_probability"] >= threshold]

    m1, m2, m3 = st.columns(3)
    m1.metric(f"At or above threshold ({100 * len(risky) / max(len(pool), 1):.1f}% of selection)", f"{len(risky):,}")
    m2.metric("Historic spend of those customers", gbp(risky["spend"].sum()))
    m3.metric("Share of selected spend", f"{100 * risky['spend'].sum() / max(pool['spend'].sum(), 1):.1f}%")

    left, right = st.columns(2)
    with left, card("churn_bands"):
        st.subheader("Customers by risk band")
        bands = pool.groupby("risk_band").size().reindex(["High", "Medium", "Low"]).fillna(0).reset_index(name="customers")
        band_chart = (
            alt.Chart(bands).mark_bar(cornerRadiusEnd=5, size=48)
            .encode(x=alt.X("risk_band:N", sort=["High", "Medium", "Low"], title=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("customers:Q", title=None),
                    color=alt.Color("risk_band:N", legend=None,
                                    scale=alt.Scale(domain=["High", "Medium", "Low"],
                                                    range=["#DC2626", "#F59E0B", "#16A34A"])),
                    tooltip=[alt.Tooltip("risk_band:N", title="Risk"), alt.Tooltip("customers:Q", title="Customers", format=",")])
            .properties(height=300)
        )
        show(band_chart)
    with right, card("churn_drivers"):
        st.subheader("What drives churn")
        drivers = query("SELECT feature, importance FROM churn_drivers ORDER BY importance DESC")
        show(hbar(drivers, "feature", "importance", "Importance", fmt=",.3f", label_fmt=".2f", height=300))

    with card("churn_table"):
        st.subheader("Highest-value customers above the threshold")
        view = risky.sort_values("spend", ascending=False).head(50)[
            ["customer_id", "segment", "churn_probability", "recency_days", "frequency", "spend"]]
        st.dataframe(
            view, hide_index=True, width="stretch",
            column_config={
                "customer_id": st.column_config.NumberColumn("Customer", format="%d"),
                "segment": "Segment",
                "churn_probability": st.column_config.ProgressColumn("Churn probability", min_value=0, max_value=1, format="%.2f"),
                "recency_days": st.column_config.NumberColumn("Days since order", format="%d"),
                "frequency": st.column_config.NumberColumn("Orders", format="%d"),
                "spend": st.column_config.NumberColumn("Spend (£)", format="localized"),
            },
        )
        st.download_button("Download this list (CSV)", view.to_csv(index=False), "at_risk_customers.csv", "text/csv")

    with st.expander("Model performance"):
        st.dataframe(query("SELECT * FROM churn_metrics"), hide_index=True, width="stretch")


# ------------------------------------------------------------------ Assistant
def _set_question(value: str):
    st.session_state["q"] = value


def page_ask():
    st.title("Ask the data")
    st.caption("An AI model writes a read-only SQL query, which is checked and then run on the database.")
    if not assistant.is_configured():
        st.info("Set GEMINI_API_KEY (free) or ANTHROPIC_API_KEY to enable the assistant.")
        return
    st.session_state.setdefault("history", [])

    examples = ["Top 5 products by revenue in March 2011",
                "How many High risk customers are Champions?",
                "Revenue by month for Germany"]
    with card("ask_box"):
        st.write("Try an example")
        for col, ex in zip(st.columns(len(examples)), examples):
            col.button(ex, key=f"ex_{ex}", on_click=_set_question, args=(ex,), width="stretch")
        question = st.text_input("Your question", key="q", max_chars=300, placeholder="Ask anything about sales, customers or churn")
        ask_clicked = st.button("Ask", type="primary")
    if ask_clicked and question.strip():
        try:
            with st.spinner("Thinking..."):
                sql, df, summary = assistant.ask(question.strip())
            st.session_state["history"].insert(0, {"q": question.strip(), "sql": sql, "df": df, "summary": summary})
        except (ValueError, RuntimeError) as e:
            st.warning(str(e))
        except Exception as e:
            st.error("Could not answer that question. Try rephrasing it.")
            with st.expander("Details"):
                st.code(str(e))

    for i, h in enumerate(st.session_state["history"]):
        with st.expander(h["q"], expanded=(i == 0)):
            st.write(h["summary"])
            st.dataframe(h["df"], hide_index=True, width="stretch")
            st.code(h["sql"], language="sql")


# ---------------------------------------------------------------- Navigation
pages = [
    st.Page(page_overview, title="Overview", icon="📊", url_path="overview", default=True),
    st.Page(page_forecast, title="Forecast", icon="🔮", url_path="forecast"),
    st.Page(page_customers, title="Customers", icon="👥", url_path="customers"),
    st.Page(page_churn, title="Churn risk", icon="⚠️", url_path="churn"),
    st.Page(page_ask, title="Ask the data", icon="💬", url_path="ask"),
]
st.navigation(pages, position="top").run()