"""Read and clean the Online Retail II dataset, then split it into 4 tables.

Works with both the UCI Excel file (2 sheets) and the Kaggle CSV version.
"""
from pathlib import Path

import pandas as pd

# Column names differ slightly between dataset versions
RENAME = {
    "Invoice": "invoice_no",
    "InvoiceNo": "invoice_no",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "unit_price",
    "UnitPrice": "unit_price",
    "Customer ID": "customer_id",
    "CustomerID": "customer_id",
    "Country": "country",
}
KEEP = [
    "invoice_no", "stock_code", "description", "quantity",
    "invoice_date", "unit_price", "customer_id", "country",
]
STR_COLS = {"Invoice": str, "InvoiceNo": str, "StockCode": str}


def find_raw_file(data_dir: Path) -> Path:
    """Pick the dataset file inside the data/ folder."""
    files = sorted(
        p for p in data_dir.iterdir()
        if p.suffix.lower() in {".csv", ".xlsx", ".xls"}
    )
    if not files:
        raise FileNotFoundError(f"No .csv/.xlsx file found in {data_dir}")
    return files[0]


def read_raw(path: Path) -> pd.DataFrame:
    """Read the raw file. Excel files have one sheet per year, so we stack them."""
    if path.suffix.lower() in {".xlsx", ".xls"}:
        sheets = pd.read_excel(path, sheet_name=None, dtype=STR_COLS)
        return pd.concat(sheets.values(), ignore_index=True)
    try:
        return pd.read_csv(path, dtype=STR_COLS)
    except UnicodeDecodeError:
        return pd.read_csv(path, dtype=STR_COLS, encoding="ISO-8859-1")


def clean(raw: pd.DataFrame):
    """Clean the raw data. Returns (tables, stats).

    tables: dict of DataFrames -> customers, products, invoices, invoice_items
    stats:  dict of row counts after each step (so every drop is explainable)
    """
    stats = {}
    df = raw.rename(columns=RENAME)[KEEP].copy()
    stats["raw rows"] = len(df)

    # 1. Rows without a customer cannot be used for customer analysis
    df = df.dropna(subset=["customer_id"])
    stats["after dropping missing customer_id"] = len(df)

    # 2. Fix types and tidy text
    df["customer_id"] = df["customer_id"].astype(int)
    df["invoice_no"] = df["invoice_no"].astype(str).str.strip().str.upper()
    df["stock_code"] = df["stock_code"].astype(str).str.strip().str.upper()
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df["quantity"] = df["quantity"].astype(int)
    df["unit_price"] = df["unit_price"].astype(float)

    # 3. Remove exact duplicate rows (the two Excel sheets overlap in Dec 2010)
    df = df.drop_duplicates()
    stats["after dropping exact duplicates"] = len(df)

    # 4. Flag cancellations (invoice numbers starting with "C").
    #    Cancelled rows keep NEGATIVE quantities on purpose: they are returns.
    df["is_cancelled"] = df["invoice_no"].str.startswith("C")

    # 5. For normal (non-cancelled) invoices, quantity and price must be positive
    bad_normal = ~df["is_cancelled"] & ((df["quantity"] <= 0) | (df["unit_price"] <= 0))
    bad_cancel = df["is_cancelled"] & (df["unit_price"] <= 0)
    df = df[~(bad_normal | bad_cancel)]
    stats["after removing invalid quantity/price"] = len(df)

    # 6. Keep real products only. Product codes start with 5 digits (e.g. 85123A);
    #    codes like POST, D, M, BANK CHARGES, TEST are fees/adjustments, not products.
    df = df[df["stock_code"].str.match(r"^\d{5}")]
    stats["after removing non-product codes"] = len(df)

    # 7. Revenue per line (negative for cancelled lines)
    df["revenue"] = (df["quantity"] * df["unit_price"]).round(2)

    # ---- Split into tables ----
    # A customer may appear with more than one country -> keep the most common one
    customers = (
        df.groupby("customer_id")["country"]
        .agg(lambda s: s.mode().iat[0])
        .reset_index()
    )

    # A stock code may have several descriptions -> keep the most common one
    descriptions = (
        df.dropna(subset=["description"])
        .assign(description=lambda d: d["description"].astype(str).str.strip())
        .groupby("stock_code")["description"]
        .agg(lambda s: s.mode().iat[0])
        .reset_index()
    )
    products = (
        pd.DataFrame({"stock_code": df["stock_code"].unique()})
        .merge(descriptions, on="stock_code", how="left")
    )

    stats["invoices linked to >1 customer (first one kept)"] = int(
        (df.groupby("invoice_no")["customer_id"].nunique() > 1).sum()
    )
    invoices = (
        df.groupby("invoice_no")
        .agg(
            customer_id=("customer_id", "first"),
            invoice_date=("invoice_date", "min"),
            is_cancelled=("is_cancelled", "first"),
        )
        .reset_index()
    )

    invoice_items = df[
        ["invoice_no", "stock_code", "quantity", "unit_price", "revenue"]
    ].reset_index(drop=True)

    tables = {
        "customers": customers,
        "products": products,
        "invoices": invoices,
        "invoice_items": invoice_items,
    }
    return tables, stats