"""Database access for the dashboard (env vars locally, env vars or Streamlit secrets when deployed)."""
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def cfg(key: str, default=None):
    value = os.getenv(key)
    if value:
        return value
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default


@st.cache_resource
def get_engine(readonly: bool = False):
    use_ro = readonly and cfg("APP_DB_USER") and cfg("APP_DB_PASSWORD")
    url = URL.create(
        "postgresql+psycopg2",
        username=cfg("APP_DB_USER") if use_ro else cfg("DB_USER"),
        password=cfg("APP_DB_PASSWORD") if use_ro else cfg("DB_PASSWORD"),
        host=cfg("DB_HOST"),
        port=int(cfg("DB_PORT", "5432")),
        database=cfg("DB_NAME", "postgres"),
    )
    return create_engine(url, connect_args={"sslmode": "require"}, pool_pre_ping=True, pool_size=3, max_overflow=2)


def to_numeric(df: pd.DataFrame) -> pd.DataFrame:
    for col in df.columns:
        if df[col].dtype == object:
            try:
                df[col] = df[col].astype(float)
            except (TypeError, ValueError):
                pass
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def query(sql: str) -> pd.DataFrame:
    with get_engine().connect() as conn:
        return to_numeric(pd.read_sql_query(text(sql), conn))