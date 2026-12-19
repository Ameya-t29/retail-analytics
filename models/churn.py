"""Churn prediction (leakage-safe).

Run from the project root:
    python models/churn.py

Definition
    cutoff = last data day - 90 days
    Features use ONLY purchases up to the cutoff.
    churned = 1 if the customer made NO purchase in the 90 days after the cutoff.
Final scoring: the trained model is applied to features as of the last data day,
giving each customer's churn risk for the next 90 days.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sqlalchemy import text
from xgboost import XGBClassifier

from db import ROOT, get_engine

WINDOW_DAYS = 90
FEATURES = [
    "recency_days", "tenure_days", "frequency", "monetary", "avg_order_value",
    "avg_days_between_orders", "orders_last_90d", "revenue_last_90d",
    "n_products", "return_ratio", "is_uk",
]
FIG_DIR = ROOT / "reports" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

INVOICES_SQL = """
SELECT i.invoice_no, i.customer_id, i.invoice_date::date AS day, i.is_cancelled,
       SUM(ii.revenue) AS value
FROM invoices i
JOIN invoice_items ii ON ii.invoice_no = i.invoice_no
GROUP BY i.invoice_no, i.customer_id, i.invoice_date, i.is_cancelled
"""
PRODUCTS_SQL = """
SELECT i.customer_id, ii.stock_code, MIN(i.invoice_date::date) AS first_day
FROM invoices i
JOIN invoice_items ii ON ii.invoice_no = i.invoice_no
WHERE NOT i.is_cancelled
GROUP BY i.customer_id, ii.stock_code
"""
CUSTOMERS_SQL = "SELECT customer_id, country FROM customers"


def load_data(engine):
    with engine.connect() as conn:
        inv = pd.read_sql_query(text(INVOICES_SQL), conn)
        prod = pd.read_sql_query(text(PRODUCTS_SQL), conn)
        cust = pd.read_sql_query(text(CUSTOMERS_SQL), conn)
    inv["day"] = pd.to_datetime(inv["day"])
    inv["value"] = inv["value"].astype(float)
    prod["first_day"] = pd.to_datetime(prod["first_day"])
    return inv, prod, cust


def build_features(asof, inv, prod, cust) -> pd.DataFrame:
    """One row per customer with at least one sale on or before `asof`."""
    sales = inv[(~inv["is_cancelled"]) & (inv["day"] <= asof)]
    canc = inv[inv["is_cancelled"] & (inv["day"] <= asof)]
    g = sales.groupby("customer_id")

    f = pd.DataFrame({
        "recency_days": (asof - g["day"].max()).dt.days,
        "tenure_days": (asof - g["day"].min()).dt.days,
        "frequency": g["invoice_no"].nunique(),
        "monetary": g["value"].sum(),
    })
    f["avg_order_value"] = f["monetary"] / f["frequency"]
    f["avg_days_between_orders"] = np.where(
        f["frequency"] > 1, (f["tenure_days"] - f["recency_days"]) / (f["frequency"] - 1), np.nan
    )

    recent = sales[sales["day"] > asof - pd.Timedelta(days=90)].groupby("customer_id")
    f["orders_last_90d"] = recent["invoice_no"].nunique()
    f["revenue_last_90d"] = recent["value"].sum()
    f[["orders_last_90d", "revenue_last_90d"]] = f[["orders_last_90d", "revenue_last_90d"]].fillna(0)

    f["n_products"] = prod[prod["first_day"] <= asof].groupby("customer_id").size()
    f["n_products"] = f["n_products"].fillna(0)

    n_canc = canc.groupby("customer_id")["invoice_no"].nunique()
    f["return_ratio"] = n_canc.reindex(f.index).fillna(0) / (f["frequency"] + n_canc.reindex(f.index).fillna(0))

    uk = cust.set_index("customer_id")["country"].eq("United Kingdom")
    f["is_uk"] = uk.reindex(f.index).fillna(False).astype(int)
    return f[FEATURES]


def churn_labels(cutoff, inv, customer_ids) -> pd.Series:
    window_end = cutoff + pd.Timedelta(days=WINDOW_DAYS)
    future = inv[(~inv["is_cancelled"]) & (inv["day"] > cutoff) & (inv["day"] <= window_end)]
    active = set(future["customer_id"].unique())
    return pd.Series([0 if c in active else 1 for c in customer_ids], index=customer_ids, name="churned")


def evaluate(name, y_true, proba) -> dict:
    y = np.asarray(y_true)
    pred = (proba >= 0.5).astype(int)
    top = np.argsort(-proba)[: int(0.2 * len(proba))]
    return {
        "model": name,
        "roc_auc": roc_auc_score(y, proba),
        "pr_auc": average_precision_score(y, proba),
        "precision_at_0.5": precision_score(y, pred, zero_division=0),
        "recall_at_0.5": recall_score(y, pred, zero_division=0),
        "churners_captured_in_top20pct": y[top].sum() / y.sum(),
    }


def make_models() -> dict:
    logit = make_pipeline(
        SimpleImputer(strategy="median"),
        FunctionTransformer(np.log1p),
        StandardScaler(),
        LogisticRegression(max_iter=2000, class_weight="balanced"),
    )
    xgb_model = XGBClassifier(
        n_estimators=300, max_depth=3, learning_rate=0.05, subsample=0.8,
        colsample_bytree=0.8, eval_metric="logloss", random_state=42,
    )
    return {"Logistic Regression": logit, "XGBoost": xgb_model}


def drivers(name, model, X_test) -> pd.DataFrame:
    """Feature importance: mean |SHAP value| for XGBoost, |coefficient| for logistic regression."""
    if name == "XGBoost":
        contrib = model.get_booster().predict(xgb.DMatrix(X_test), pred_contribs=True)
        imp = np.abs(contrib[:, :-1]).mean(axis=0)  # last column is the bias term
    else:
        imp = np.abs(model[-1].coef_[0])
    return pd.DataFrame({"feature": FEATURES, "importance": imp}).sort_values("importance", ascending=False)


def risk_band(p: pd.Series) -> pd.Series:
    return pd.cut(p, bins=[-0.01, 0.4, 0.7, 1.01], labels=["Low", "Medium", "High"]).astype(str)


def save_to_db(engine, scores, metrics_df, drivers_df, best):
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS churn_scores"))
        conn.execute(text("""
            CREATE TABLE churn_scores (
                customer_id       INTEGER PRIMARY KEY REFERENCES customers (customer_id),
                churn_probability NUMERIC(6,4) NOT NULL,
                risk_band         TEXT         NOT NULL,
                model             TEXT         NOT NULL
            )
        """))
        scores.assign(model=best).to_sql("churn_scores", conn, if_exists="append", index=False)
        metrics_df.to_sql("churn_metrics", conn, if_exists="replace", index=False)
        drivers_df.assign(model=best).to_sql("churn_drivers", conn, if_exists="replace", index=False)
    print(f"Saved churn_scores ({len(scores):,} rows), churn_metrics, churn_drivers.")


def main():
    engine = get_engine()
    inv, prod, cust = load_data(engine)
    last_day = inv.loc[~inv["is_cancelled"], "day"].max()
    cutoff = last_day - pd.Timedelta(days=WINDOW_DAYS)
    print(f"Last data day: {last_day.date()} | cutoff: {cutoff.date()} | churn window: {WINDOW_DAYS} days")

    X = build_features(cutoff, inv, prod, cust)
    y = churn_labels(cutoff, inv, X.index)
    print(f"Customers at cutoff: {len(X):,} | churn rate: {100 * y.mean():.1f}%")

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
    models, rows, probas = make_models(), [], {}
    for name, model in models.items():
        model.fit(X_tr, y_tr)
        probas[name] = model.predict_proba(X_te)[:, 1]
        rows.append(evaluate(name, y_te, probas[name]))
    metrics_df = pd.DataFrame(rows).sort_values("roc_auc", ascending=False).reset_index(drop=True)
    print("\nTest-set results:")
    print(metrics_df.round(3).to_string(index=False))
    best = metrics_df.loc[0, "model"]
    print(f"\nBest model: {best}")
    metrics_df.round(4).to_csv(ROOT / "reports" / "churn_metrics.csv", index=False)

    drivers_df = drivers(best, models[best], X_te)
    print("\nTop churn drivers:")
    print(drivers_df.round(4).to_string(index=False))
    fig, ax = plt.subplots(figsize=(8, 4.5))
    d = drivers_df.iloc[::-1]
    ax.barh(d["feature"], d["importance"], color="#2563eb")
    ax.set_title(f"Churn drivers ({best})")
    ax.set_xlabel("Importance")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "churn_drivers.png", dpi=130)
    plt.close(fig)

    # Refit on all labelled customers, then score everyone as of the last data day
    final = clone(models[best]).fit(X, y)
    X_now = build_features(last_day, inv, prod, cust)
    proba = pd.Series(final.predict_proba(X_now)[:, 1], index=X_now.index)
    scores = pd.DataFrame({
        "customer_id": X_now.index,
        "churn_probability": proba.round(4).to_numpy(),
        "risk_band": risk_band(proba).to_numpy(),
    })
    print("\nRisk band counts (next 90 days):")
    print(scores["risk_band"].value_counts().to_string())
    save_to_db(engine, scores, metrics_df.round(4), drivers_df.round(5), best)


if __name__ == "__main__":
    main()