"""Day 4: RFM customer segmentation with K-Means.

Run from the project root:
    python models/segmentation.py

RFM per customer (sales only, returns excluded):
    Recency   = days since the customer's last purchase (as of the day after the data ends)
    Frequency = number of distinct invoices
    Monetary  = total revenue
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text

from db import ROOT, get_engine

K_RANGE = range(3, 7)   # candidate numbers of segments
FORCE_K = None          # set to e.g. 4 to override the automatic choice
FIG_DIR = ROOT / "reports" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

RFM_SQL = """
SELECT i.customer_id,
       ((SELECT MAX(invoice_date)::date FROM invoices) + 1 - MAX(i.invoice_date)::date) AS recency_days,
       COUNT(DISTINCT i.invoice_no) AS frequency,
       SUM(ii.revenue)              AS monetary
FROM invoices i
JOIN invoice_items ii ON ii.invoice_no = i.invoice_no
WHERE NOT i.is_cancelled
GROUP BY i.customer_id
"""


def load_rfm(engine) -> pd.DataFrame:
    with engine.connect() as conn:
        df = pd.read_sql_query(text(RFM_SQL), conn)
    df["recency_days"] = df["recency_days"].astype(int)
    df["frequency"] = df["frequency"].astype(int)
    df["monetary"] = df["monetary"].astype(float)
    return df


def choose_k(X):
    rows = []
    for k in K_RANGE:
        km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
        rows.append({"k": k, "inertia": km.inertia_, "silhouette": silhouette_score(X, km.labels_)})
    table = pd.DataFrame(rows)
    best_k = int(table.loc[table["silhouette"].idxmax(), "k"])
    return best_k, table


def name_segments(profile: pd.DataFrame) -> dict:
    """Heuristic business names from each cluster's average R, F, M. Review them!"""
    med_r = profile["recency_days"].median()
    med_f = profile["frequency"].median()
    med_m = profile["monetary"].median()
    top = profile["monetary"].idxmax()
    names = {}
    for c, row in profile.iterrows():
        if c == top:
            n = "Champions"
        elif row["recency_days"] > med_r:
            n = "At Risk" if row["monetary"] >= med_m else "Lost / Low Value"
        else:
            n = "Loyal" if row["frequency"] >= med_f else "New / Occasional"
        names[c] = n
    seen = {}
    for c in sorted(names):  # keep names unique
        seen[names[c]] = seen.get(names[c], 0) + 1
        if seen[names[c]] > 1:
            names[c] = f"{names[c]} ({seen[names[c]]})"
    return names


def build_segments(rfm: pd.DataFrame):
    X_raw = np.log1p(rfm[["recency_days", "frequency", "monetary"]])  # tame the skew
    X = StandardScaler().fit_transform(X_raw)

    k, k_table = choose_k(X)
    if FORCE_K:
        k = FORCE_K
    km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)

    out = rfm.copy()
    out["cluster"] = km.labels_
    profile = out.groupby("cluster").agg(
        customers=("customer_id", "count"),
        recency_days=("recency_days", "mean"),
        frequency=("frequency", "mean"),
        monetary=("monetary", "mean"),
        revenue=("monetary", "sum"),
    )
    names = name_segments(profile)
    out["segment"] = out["cluster"].map(names)
    profile["segment"] = profile.index.map(names)
    profile["pct_customers"] = 100 * profile["customers"] / profile["customers"].sum()
    profile["pct_revenue"] = 100 * profile["revenue"] / profile["revenue"].sum()
    profile = profile.sort_values("monetary", ascending=False)
    return out, profile, k, k_table


def save_to_db(engine, seg: pd.DataFrame):
    cols = ["customer_id", "recency_days", "frequency", "monetary", "cluster", "segment"]
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS customer_segments"))
        conn.execute(text("""
            CREATE TABLE customer_segments (
                customer_id   INTEGER PRIMARY KEY REFERENCES customers (customer_id),
                recency_days  INTEGER       NOT NULL,
                frequency     INTEGER       NOT NULL,
                monetary      NUMERIC(14,2) NOT NULL,
                cluster       INTEGER       NOT NULL,
                segment       TEXT          NOT NULL
            )
        """))
        seg[cols].round({"monetary": 2}).to_sql("customer_segments", conn, if_exists="append", index=False)
    print(f"Saved {len(seg):,} rows to table 'customer_segments'.")


def make_charts(seg: pd.DataFrame, profile: pd.DataFrame):
    plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False})

    fig, ax = plt.subplots(figsize=(8, 5.5))
    for name, g in seg.groupby("segment"):
        ax.scatter(g["frequency"], g["monetary"], s=8, alpha=0.5, label=name)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Frequency (invoices, log scale)")
    ax.set_ylabel("Monetary (revenue, log scale)")
    ax.set_title("Customer segments")
    ax.legend(markerscale=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "segments_scatter.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = np.arange(len(profile))
    ax.bar(x - 0.2, profile["pct_customers"], 0.4, label="% of customers", color="#94a3b8")
    ax.bar(x + 0.2, profile["pct_revenue"], 0.4, label="% of revenue", color="#2563eb")
    ax.set_xticks(x)
    ax.set_xticklabels(profile["segment"], rotation=15, ha="right")
    ax.set_ylabel("%")
    ax.set_title("Share of customers vs share of revenue by segment")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "segments_share.png")
    plt.close(fig)


def main():
    engine = get_engine()
    rfm = load_rfm(engine)
    print(f"Customers with at least one sale: {len(rfm):,}")

    seg, profile, k, k_table = build_segments(rfm)
    print("\nChoosing K (higher silhouette is better):")
    print(k_table.round(3).to_string(index=False))
    print(f"\nChosen K = {k}")

    show = profile[["segment", "customers", "pct_customers", "recency_days",
                    "frequency", "monetary", "pct_revenue"]].round(1)
    print("\nSegment profile (averages per customer):")
    print(show.to_string(index=False))
    show.to_csv(ROOT / "reports" / "segment_profile.csv", index=False)

    make_charts(seg, profile)
    save_to_db(engine, seg)
    print(f"Charts saved in {FIG_DIR}")


if __name__ == "__main__":
    main()