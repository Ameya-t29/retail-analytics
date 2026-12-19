"""Day 3: weekly demand (revenue) forecasting.

Run from the project root:
    python models/forecast.py

What it does
1. Pulls daily sales from the daily_sales view and turns them into weekly revenue.
2. Holds out the LAST 12 weeks as a test set (time-based split, no shuffling).
3. Compares: two baselines, Prophet, and XGBoost on the test weeks.
4. Saves a chart, a metrics CSV, and writes results to the `forecasts` table.
5. Refits the best model on all data and forecasts the next 12 weeks.
"""
import logging
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sqlalchemy import text

from db import ROOT, get_engine

HORIZON = 12  # weeks to forecast / hold out
USE_PROPHET = False  # Prophet will not start on this Windows setup; set True to try it
FIG_DIR = ROOT / "reports" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
warnings.filterwarnings("ignore")
logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
logging.getLogger("prophet").setLevel(logging.WARNING)


# ------------------------------------------------------------------ data prep
def to_weekly(daily: pd.DataFrame) -> pd.Series:
    """daily: columns sale_date, revenue -> weekly revenue (weeks end on Sunday)."""
    s = daily.set_index("sale_date")["revenue"].astype(float)
    first, last = s.index.min(), s.index.max()
    # days with no sales (weekends, holiday closure) become 0 revenue
    s = s.reindex(pd.date_range(first, last, freq="D"), fill_value=0.0)
    weekly = s.resample("W-SUN").sum()
    # drop incomplete weeks at the edges (the shop trades Mon-Fri/Sun)
    if last.weekday() < 4:
        print(f"Dropping last partial week ending {weekly.index[-1].date()}")
        weekly = weekly.iloc[:-1]
    if first.weekday() > 1:
        print(f"Dropping first partial week ending {weekly.index[0].date()}")
        weekly = weekly.iloc[1:]
    weekly.index.name = "week_end"
    weekly.name = "revenue"
    return weekly


def load_weekly(engine) -> pd.Series:
    with engine.connect() as conn:
        daily = pd.read_sql_query(
            text("SELECT sale_date, revenue FROM daily_sales ORDER BY sale_date"), conn
        )
    daily["sale_date"] = pd.to_datetime(daily["sale_date"])
    return to_weekly(daily)


def extend(series: pd.Series, periods: int):
    """Return the series extended with NaN future weeks, and the future index."""
    future = pd.date_range(series.index[-1] + pd.Timedelta(days=7), periods=periods, freq="W-SUN")
    return series.reindex(series.index.append(future)), future


# -------------------------------------------------------------------- metrics
def metrics(actual, pred) -> dict:
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    err = pred - actual
    return {
        "MAPE_%": 100 * np.mean(np.abs(err) / actual),
        "WAPE_%": 100 * np.abs(err).sum() / actual.sum(),
        "MAE": np.mean(np.abs(err)),
        "RMSE": np.sqrt(np.mean(err ** 2)),
    }


# ---------------------------------------------------------------------- models
def seasonal_naive(ext: pd.Series, future_index) -> pd.Series:
    """Baseline 1: same week last year."""
    return ext.shift(52).reindex(future_index)


def flat_mean(train: pd.Series, future_index, weeks: int = 8) -> pd.Series:
    """Baseline 2: average of the last 8 training weeks (ignores seasonality)."""
    return pd.Series(train.iloc[-weeks:].mean(), index=future_index)


def prophet_forecast(train: pd.Series, future_index):
    from prophet import Prophet

    df = pd.DataFrame({"ds": train.index, "y": train.values})
    model = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False)
    model.fit(df)
    pred = model.predict(pd.DataFrame({"ds": future_index}))
    return pd.Series(np.clip(pred["yhat"].to_numpy(), 0, None), index=future_index)


def make_features(s: pd.Series) -> pd.DataFrame:
    """Features known at forecast time: calendar + what happened a year ago."""
    f = pd.DataFrame(index=s.index)
    f["week_of_year"] = s.index.isocalendar().week.astype(int).to_numpy()
    f["month"] = s.index.month
    f["lag_52"] = s.shift(52)
    ly = pd.concat([s.shift(51), s.shift(52), s.shift(53)], axis=1)
    f["ly_avg3"] = ly.mean(axis=1).where(ly.notna().all(axis=1))  # smoothed last-year level
    return f


def xgb_forecast(ext: pd.Series, train_end, future_index):
    from xgboost import XGBRegressor

    X = make_features(ext)
    train_mask = ext.index <= train_end
    model = XGBRegressor(
        n_estimators=300, max_depth=3, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, random_state=42,
    )
    model.fit(X[train_mask], ext[train_mask])  # XGBoost handles the early NaN lags itself
    return pd.Series(np.clip(model.predict(X.loc[future_index]), 0, None), index=future_index)


def run_models(full: pd.Series, train_end, future_index, ext: pd.Series) -> dict:
    """Run every model for the given future weeks. ext = full series (+NaN future)."""
    train = full[full.index <= train_end]
    out = {
        "Seasonal naive (last year)": seasonal_naive(ext, future_index),
        "Flat mean (last 8 wks)": flat_mean(train, future_index),
    }
    if USE_PROPHET:
        try:
            out["Prophet"] = prophet_forecast(train, future_index)
        except Exception as e:
            print(f"Prophet failed ({type(e).__name__}) - skipping it, continuing with the other models.")
    out["XGBoost"] = xgb_forecast(ext, train_end, future_index)
    return out


# ------------------------------------------------------------------- plotting
def plot_test(full, test, preds):
    fig, ax = plt.subplots(figsize=(11, 5))
    hist = full.iloc[-HORIZON - 40:]
    ax.plot(hist.index, hist / 1e3, color="black", lw=1.5, label="Actual")
    for name, p in preds.items():
        ax.plot(p.index, p / 1e3, marker="o", ms=3, lw=1.2, label=name)
    ax.axvline(test.index[0], color="gray", ls="--")
    ax.text(test.index[0], ax.get_ylim()[1] * 0.97, " test period", fontsize=8, color="gray", va="top")
    ax.set_ylabel("Weekly revenue (thousands)")
    ax.set_title(f"Forecast comparison on the last {HORIZON} weeks")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "forecast_comparison.png", dpi=130)
    plt.close(fig)


def plot_future(full, future_pred, name):
    fig, ax = plt.subplots(figsize=(11, 5))
    hist = full.iloc[-60:]
    ax.plot(hist.index, hist / 1e3, color="black", label="Actual")
    ax.plot(future_pred.index, future_pred / 1e3, color="#2563eb", marker="o", ms=3, label=f"Forecast ({name})")
    ax.set_ylabel("Weekly revenue (thousands)")
    ax.set_title(f"Next {HORIZON} weeks forecast")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "forecast_next_weeks.png", dpi=130)
    plt.close(fig)


# ------------------------------------------------------------- save to database
def save_to_db(engine, test_preds, test_actual, future_pred, best_name):
    rows = []
    for name, p in test_preds.items():
        for d, v in p.items():
            rows.append((d.date(), name, "test", None if pd.isna(v) else round(float(v), 2),
                         round(float(test_actual[d]), 2)))
    for d, v in future_pred.items():
        rows.append((d.date(), best_name, "future", round(float(v), 2), None))
    df = pd.DataFrame(rows, columns=["week_end", "model", "kind", "forecast", "actual"])
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS forecasts"))
        conn.execute(text("""
            CREATE TABLE forecasts (
                week_end  DATE          NOT NULL,
                model     TEXT          NOT NULL,
                kind      TEXT          NOT NULL,   -- 'test' (held-out weeks) or 'future'
                forecast  NUMERIC(14,2),
                actual    NUMERIC(14,2)
            )
        """))
        df.to_sql("forecasts", conn, if_exists="append", index=False)
    print(f"Saved {len(df)} rows to table 'forecasts'.")


# ------------------------------------------------------------------------ main
def main():
    engine = get_engine()
    full = load_weekly(engine)
    print(f"\nWeekly series: {len(full)} weeks, {full.index[0].date()} -> {full.index[-1].date()}")

    # ---- 1. Evaluate on the last 12 weeks (time-based split)
    train, test = full.iloc[:-HORIZON], full.iloc[-HORIZON:]
    print(f"Train: {len(train)} weeks | Test: {len(test)} weeks "
          f"({test.index[0].date()} -> {test.index[-1].date()})")
    test_preds = run_models(full, train.index[-1], test.index, ext=full)

    results = []
    for name, p in test_preds.items():
        if p.isna().any():
            print(f"{name}: skipped (missing predictions)")
            continue
        results.append({"model": name, **metrics(test.values, p.values)})
    res = pd.DataFrame(results).sort_values("WAPE_%").reset_index(drop=True)
    print("\nResults on the held-out weeks (lower is better):")
    print(res.round(2).to_string(index=False))
    res.round(2).to_csv(ROOT / "reports" / "forecast_metrics.csv", index=False)

    best = res.loc[0, "model"]
    base = res.loc[res["model"] == "Seasonal naive (last year)", "WAPE_%"].iloc[0]
    gain = 100 * (base - res.loc[0, "WAPE_%"]) / base
    if best == "Seasonal naive (last year)":
        print("\nBest model is the seasonal-naive baseline: the ML models did not beat it. "
              "Report that honestly.")
    else:
        print(f"\nBest model: {best} - WAPE is {gain:.1f}% lower than the seasonal-naive baseline.")
    plot_test(full, test, test_preds)

    # ---- 2. Refit on all data, forecast the next 12 weeks with the best model
    ext, future_index = extend(full, HORIZON)
    future_all = run_models(full, full.index[-1], future_index, ext=ext)
    future_pred = future_all[best]
    plot_future(full, future_pred, best)

    save_to_db(engine, test_preds, test, future_pred, best)
    print(f"Charts saved in {FIG_DIR}")


if __name__ == "__main__":
    main()