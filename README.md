# Retail Analytics Platform

End-to-end data science project on the Online Retail II dataset (UK online gift retailer, Dec 2009 - Dec 2011):
a PostgreSQL (Supabase) data warehouse, an ETL pipeline, demand forecasting, RFM customer segmentation,
churn prediction, a Streamlit dashboard and a read-only text-to-SQL assistant.

Dataset: Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository.
https://doi.org/10.24432/C5CG6D. The dataset is shared under the
[CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/).

## Architecture
```
Raw dataset -> ETL (pandas) -> PostgreSQL (Supabase)
                                   |
        +--------------------------+--------------------------+
   Forecasting               Segmentation (RFM)             Churn model
   (baselines, XGBoost)      (K-Means)                      (Logistic, XGBoost)
        +--------------------------+--------------------------+
                                   |
              forecasts / customer_segments / churn_scores tables
                                   |
                    Streamlit dashboard + AI assistant (Docker, Render)
```

## Features
- ETL pipeline to clean transactions and load a PostgreSQL warehouse.
- Weekly demand forecasts compared against seasonal and flat baselines.
- RFM segmentation with K-Means clustering and churn-risk scoring.
- Streamlit dashboard for revenue, forecasts, customer segments, and churn.
- Natural-language questions translated into read-only SQL.

## Database
`customers`, `products`, `invoices`, `invoice_items` (star-style schema with primary/foreign keys and indexes),
view `daily_sales`, and model output tables `forecasts`, `customer_segments`, `churn_scores`, `churn_metrics`, `churn_drivers`.

## Assistant safety
The assistant is intended to run with a dedicated read-only database role. It limits result rows and query duration; configure the role using `sql/readonly_role.sql`.

## Key findings (measured)
- Sales revenue 17.07M; returns about 4% of sales.
- Sep-Nov generate 38.8% (2010) and 40.2% (2011) of Jan-Nov revenue; Jan-Nov revenue was flat year over year (+0.1%).
- Top 20% of customers generate 77.2% of sales revenue; the UK accounts for 83.7%.
- The shop closes around Dec 24 - Jan 3, so December totals are lower.

## Segments (K-Means, K=4 chosen by silhouette 0.366)
| Segment | Customers | % customers | % revenue |
|---|---|---|---|
| Champions | 1,191 | 20.4 | 73.5 |
| At Risk | 1,447 | 24.7 | 16.7 |
| New / Occasional | 1,260 | 21.5 | 6.2 |
| Lost / Low Value | 1,954 | 33.4 | 3.6 |

## Forecasting
Weekly revenue, time-based split (last 12 weeks held out).
Results: `reports/forecast_metrics.csv`.

| Model | WAPE % |
|---|---|
| XGBoost | 17.56 |
| Seasonal naive (last year) | 19.86 |
| Flat mean (last 8 weeks) | 40.18 |

## Churn
Cutoff = last data day - 90 days; features use only data before the cutoff; label = no purchase in the following 90 days.
Results: `reports/churn_metrics.csv`.

| Model | ROC-AUC | PR-AUC | Churners captured in top 20% |
|---|---|---|---|
| Logistic Regression | 0.7987 | 0.8167 | 31.0% |
| XGBoost | 0.8030 | 0.8205 | 31.7% |

## Run locally
```
python -m venv .venv && .venv\Scripts\activate      # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                               # then fill in Supabase credentials
python run_pipeline.py                               # or: python run_pipeline.py --skip-load
streamlit run app/streamlit_app.py
```

## Limitations
- Public, static data from a single retailer; two years of history give only two seasonal cycles.
- Churn is trained on one 90-day window (Sep-Dec, peak season), so rates may differ in other periods.
- Segment names are rule-based labels on K-Means clusters.
- Prophet was tested but did not run in the Windows environment, so it is not part of the comparison.

## Structure
```
etl/        clean_data.py, load_data.py
sql/        schema.sql, views.sql, analytics.sql, checks.sql, readonly_role.sql
models/     db.py, eda_charts.py, forecast.py, segmentation.py, churn.py
app/        streamlit_app.py, assistant.py, common.py
reports/    figures and metrics (generated)
```

Developed by Ameya Tamanekar.