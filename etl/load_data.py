"""Clean the dataset, create the tables in Postgres, bulk-load, and verify.

Run from the project root:
    python etl/load_data.py
WARNING: this drops and recreates all tables (see sql/schema.sql).
"""
import io
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from clean_data import clean, find_raw_file, read_raw

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Load order matters because of foreign keys
LOAD_ORDER = {
    "customers": ["customer_id", "country"],
    "products": ["stock_code", "description"],
    "invoices": ["invoice_no", "customer_id", "invoice_date", "is_cancelled"],
    "invoice_items": ["invoice_no", "stock_code", "quantity", "unit_price", "revenue"],
}


def get_engine():
    needed = ["DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"]
    missing = [k for k in needed if not os.getenv(k)]
    if missing:
        sys.exit(f"Missing values in .env: {', '.join(missing)}")
    url = URL.create(
        "postgresql+psycopg2",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),  # built from parts, so special characters are safe
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT")),
        database=os.getenv("DB_NAME"),
    )
    return create_engine(url, connect_args={"sslmode": "require"})


def create_schema(conn):
    sql = (ROOT / "sql" / "schema.sql").read_text()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
    print("Schema created.")


def create_views(conn):
    sql = (ROOT / "sql" / "views.sql").read_text()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
    print("Views created.")


def copy_table(conn, df, table, columns):
    """Fast bulk insert using PostgreSQL COPY."""
    buf = io.StringIO()
    df[columns].to_csv(buf, index=False, header=False)
    buf.seek(0)
    sql = f"COPY {table} ({', '.join(columns)}) FROM STDIN WITH (FORMAT csv)"
    with conn.cursor() as cur:
        cur.copy_expert(sql, buf)
    conn.commit()
    print(f"  loaded {len(df):>9,} rows into {table}")


def verify(conn, tables):
    """Compare row counts and total revenue between Pandas and the database."""
    print("\nVerification (Pandas vs database):")
    ok = True
    with conn.cursor() as cur:
        for name, df in tables.items():
            cur.execute(f"SELECT COUNT(*) FROM {name}")
            db_count = cur.fetchone()[0]
            match = db_count == len(df)
            ok &= match
            print(f"  {name:<14} pandas={len(df):>9,}  db={db_count:>9,}  {'OK' if match else 'MISMATCH'}")

        cur.execute("SELECT COALESCE(SUM(revenue), 0) FROM invoice_items")
        db_rev = float(cur.fetchone()[0])
        pd_rev = float(tables["invoice_items"]["revenue"].sum())
        match = abs(db_rev - pd_rev) < 0.05
        ok &= match
        print(f"  total revenue  pandas={pd_rev:>13,.2f}  db={db_rev:>13,.2f}  {'OK' if match else 'MISMATCH'}")
    print("\nAll checks passed." if ok else "\nSome checks FAILED - investigate before moving on.")


def main():
    data_dir = ROOT / "data"
    raw_path = find_raw_file(data_dir)
    print(f"Reading {raw_path.name} (Excel files can take a minute or two)...")
    raw = read_raw(raw_path)

    tables, stats = clean(raw)
    print("\nCleaning summary:")
    for step, n in stats.items():
        print(f"  {step:<52} {n:>10,}")

    engine = get_engine()
    conn = engine.raw_connection()
    try:
        create_schema(conn)
        print("Loading tables:")
        for name, cols in LOAD_ORDER.items():
            copy_table(conn, tables[name], name, cols)
        create_views(conn)
        verify(conn, tables)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()