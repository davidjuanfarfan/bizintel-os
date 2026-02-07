import pandas as pd
from sqlalchemy import text

from bizintel.warehouse.sqlite import get_engine

TABLE = "etl_metadata"


def ensure_metadata_table():
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text(f"""
        CREATE TABLE IF NOT EXISTS {TABLE} (
            source TEXT PRIMARY KEY,
            last_paid_at TEXT,
            updated_at TEXT
        )
        """))


def get_last_paid_at(source: str) -> str | None:
    engine = get_engine()
    df = pd.read_sql_query(
        f"SELECT last_paid_at FROM {TABLE} WHERE source = ?",
        engine,
        params=(source,),
    )
    if df.empty:
        return None
    return df.loc[0, "last_paid_at"]


def set_last_paid_at(source: str, last_paid_at: str):
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(
            text(f"""
            INSERT INTO {TABLE}(source, last_paid_at, updated_at)
            VALUES (:source, :last_paid_at, datetime('now'))
            ON CONFLICT(source) DO UPDATE SET
              last_paid_at=excluded.last_paid_at,
              updated_at=datetime('now');
            """),
            {"source": source, "last_paid_at": last_paid_at},
        )


def delete_source(source: str):
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(
            text(f"DELETE FROM {TABLE} WHERE source = :source"),
            {"source": source},
        )
