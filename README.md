# 📊 Retail Analytics Platform

**Turning raw retail transactions into actionable business insights using SQL, Machine Learning, and interactive analytics.**

An end-to-end retail analytics solution that transforms raw sales data into a PostgreSQL data warehouse, generates demand forecasts, segments customers, predicts churn risk, and delivers business insights through an interactive Streamlit dashboard with a natural-language SQL assistant.

[Live Demo](https://retail-analytics-mskamt.streamlit.app/ask) · [GitHub Repository](https://github.com/Ameya-t29/retail-analytics)

![Python](https://img.shields.io/badge/Python-3.11+-blue?style=flat-square)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791?style=flat-square)
![Machine Learning](https://img.shields.io/badge/ML-XGBoost%20%7C%20Scikit--learn-orange?style=flat-square)
![Dashboard](https://img.shields.io/badge/Dashboard-Streamlit-red?style=flat-square)

---

## 🚀 Key Features

- **Data Engineering:** ETL pipeline using Pandas to clean, transform, and load retail transactions into PostgreSQL.
- **Demand Forecasting:** Predicts weekly sales for the next 12 weeks using XGBoost and seasonal baselines.
- **Customer Segmentation:** Uses RFM analysis and K-Means clustering to identify customer groups.
- **Churn Prediction:** Predicts customer churn risk using Logistic Regression and XGBoost.
- **Interactive Dashboard:** Visualizes revenue trends, forecasts, customer segments, and churn insights.
- **AI-Powered SQL Assistant:** Converts natural-language business questions into validated, read-only SQL queries.

## 📈 Dataset & Key Insights

**Dataset:** [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii)

Analyzes two years of UK online retail transactions (December 2009 – December 2011).

| Metric | Value |
|---|---:|
| Invoice Lines | 794,163 |
| Invoices | 43,876 |
| Customers | 5,875 |
| Sales Revenue | £17.1M |

**Key Business Findings:**
- The top 20% of customers contribute **77.2% of total revenue**.
- The UK accounts for **83.7% of revenue**.
- September–November contributes approximately **39–40% of January–November revenue**.
- Sales remained nearly flat between January–November 2010 and 2011.

## 🤖 Machine Learning Models

| Use Case | Techniques |
|---|---|
| Demand Forecasting | XGBoost, Seasonal Naive, Moving Average |
| Customer Segmentation | RFM Analysis, K-Means Clustering |
| Churn Prediction | Logistic Regression, XGBoost |

Models are evaluated using time-aware validation, WAPE/MAPE for forecasting, and ROC-AUC for churn prediction.

## 📊 Interactive Dashboard

The Streamlit dashboard provides five analytical modules:

1. **Overview:** Revenue KPIs, sales trends, countries, and product performance.
2. **Forecast:** Model comparisons and future revenue predictions.
3. **Customers:** Customer segmentation, spending patterns, and customer-level insights.
4. **Churn Risk:** Risk scores, customer filtering, and downloadable at-risk customer lists.
5. **Ask the Data:** Natural-language questions converted into SQL queries.

### 🔒 SQL Assistant Security

The text-to-SQL assistant follows a read-only execution architecture:

- Schema-only context provided to the LLM.
- Only validated single `SELECT` queries are permitted.
- Read-only database transactions.
- Query timeout and result row limits.
- Dedicated read-only database credentials.

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Data Processing | Pandas, NumPy |
| Database | PostgreSQL, Supabase |
| Machine Learning | Scikit-learn, XGBoost |
| Explainability | SHAP-style feature contributions |
| Visualization | Plotly |
| Dashboard | Streamlit |
| AI Integration | LLM-based Text-to-SQL |

---

**Developed by Ameya Tamanekar**

[GitHub](https://github.com/Ameya-t29) · [LinkedIn](https://www.linkedin.com/in/ameya-tamanekar-75b815365)
