# src/bizintel/warehouse/query.py
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pandas as pd

from bizintel.warehouse.backend import get_backend, get_bq_dataset, get_sqlite_engine

BACKEND = get_backend()
DS = get_bq_dataset()  # ejemplo: "bizintel-os.bizintel"


def dataset_target() -> str:
    return DS


# -----------------------------
# Backend runners
# -----------------------------
def _run_sql(sql: str, params: dict | None = None) -> pd.DataFrame:
    params = params or {}

    if BACKEND == "sqlite":
        eng = get_sqlite_engine()
        return pd.read_sql_query(sql, eng, params=params)

    if BACKEND == "bigquery":
        from google.cloud import bigquery

        client = bigquery.Client()  # usa GOOGLE_CLOUD_PROJECT / ADC
        job_config = bigquery.QueryJobConfig(query_parameters=[])

        # Named params: :name  ->  @name (BigQuery)
        bq_sql = sql
        for k in params.keys():
            bq_sql = bq_sql.replace(f":{k}", f"@{k}")

        # Infer tipos simples
        qparams = []
        for k, v in params.items():
            if isinstance(v, bool):
                qparams.append(bigquery.ScalarQueryParameter(k, "BOOL", v))
            elif isinstance(v, int):
                qparams.append(bigquery.ScalarQueryParameter(k, "INT64", v))
            elif isinstance(v, float):
                qparams.append(bigquery.ScalarQueryParameter(k, "FLOAT64", v))
            else:
                qparams.append(bigquery.ScalarQueryParameter(k, "STRING", str(v)))

        job_config.query_parameters = qparams
        job = client.query(bq_sql, job_config=job_config)
        return job.to_dataframe()

    raise RuntimeError(f"Backend no soportado: {BACKEND}")


def _bq_table(name: str) -> str:
    # DS viene como "project.dataset"
    return f"`{DS}.{name}`"


def _bq_tx_date_expr(col: str = "tx_date") -> str:
    """
    Normaliza fechas en BigQuery:
    - "YYYY-MM-DD" -> PARSE_DATE
    - "MM/DD"      -> crea DATE(año_actual, MM, DD)
    - "MM/DD/YYYY" -> PARSE_DATE
    """
    return f"""
    CASE
      WHEN REGEXP_CONTAINS({col}, r'^\\d{{4}}-\\d{{2}}-\\d{{2}}$')
        THEN PARSE_DATE('%Y-%m-%d', {col})

      WHEN REGEXP_CONTAINS({col}, r'^\\d{{1,2}}/\\d{{1,2}}/\\d{{4}}$')
        THEN PARSE_DATE('%m/%d/%Y', {col})

      WHEN REGEXP_CONTAINS({col}, r'^\\d{{1,2}}/\\d{{1,2}}$')
        THEN DATE(
          EXTRACT(YEAR FROM CURRENT_DATE()),
          SAFE_CAST(SPLIT({col}, '/')[OFFSET(0)] AS INT64),
          SAFE_CAST(SPLIT({col}, '/')[OFFSET(1)] AS INT64)
        )
      ELSE NULL
    END
    """


# -----------------------------
# PAYMENTS
# -----------------------------
def total_revenue_paid() -> float:
    if BACKEND == "bigquery":
        df = _run_sql(
            f"""
            SELECT COALESCE(SUM(amount), 0) AS value
            FROM {_bq_table("payments")}
            WHERE status = 'paid'
            """
        )
    else:
        df = _run_sql(
            """
            SELECT COALESCE(SUM(amount), 0) AS value
            FROM payments
            WHERE status = 'paid'
            """
        )
    return float(df.iloc[0]["value"]) if not df.empty else 0.0


def revenue_last_days(days: int = 7) -> float:
    if BACKEND == "bigquery":
        df = _run_sql(
            f"""
            SELECT COALESCE(SUM(amount), 0) AS value
            FROM {_bq_table("payments")}
            WHERE status = 'paid'
              AND DATE(SAFE_CAST(paid_at AS DATETIME)) >= DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)
            """,
            {"days": int(days)},
        )
    else:
        cutoff = (datetime.utcnow() - timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%S")
        df = _run_sql(
            """
            SELECT COALESCE(SUM(amount), 0) AS value
            FROM payments
            WHERE status = 'paid'
              AND paid_at >= :cutoff
            """,
            {"cutoff": cutoff},
        )
    return float(df.iloc[0]["value"]) if not df.empty else 0.0


def payments_series_last_days(days: int = 7) -> pd.DataFrame:
    if BACKEND == "bigquery":
        return _run_sql(
            f"""
            SELECT FORMAT_DATE('%Y-%m-%d', DATE(SAFE_CAST(paid_at AS DATETIME))) AS dt,
                   COALESCE(SUM(amount), 0) AS revenue
            FROM {_bq_table("payments")}
            WHERE status = 'paid'
              AND DATE(SAFE_CAST(paid_at AS DATETIME)) >= DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)
            GROUP BY dt
            ORDER BY dt
            """,
            {"days": int(days)},
        )

    cutoff = (datetime.utcnow() - timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%S")
    return _run_sql(
        """
        SELECT substr(paid_at, 1, 10) AS dt,
               COALESCE(SUM(amount), 0) AS revenue
        FROM payments
        WHERE status = 'paid'
          AND paid_at >= :cutoff
        GROUP BY substr(paid_at, 1, 10)
        ORDER BY dt
        """,
        {"cutoff": cutoff},
    )


# -----------------------------
# BANK TRANSACTIONS
# -----------------------------
def latest_bank_balance() -> float:
    if BACKEND == "bigquery":
        df = _run_sql(
            f"""
            SELECT COALESCE(balance, 0) AS balance
            FROM (
              SELECT balance,
                     {_bq_tx_date_expr("tx_date")} AS tx_dt
              FROM {_bq_table("bank_transactions")}
            )
            WHERE tx_dt IS NOT NULL
            ORDER BY tx_dt DESC
            LIMIT 1
            """
        )
        return float(df.iloc[0]["balance"]) if not df.empty else 0.0

    df = _run_sql(
        """
        SELECT COALESCE(balance, 0) AS balance
        FROM bank_transactions
        ORDER BY tx_date DESC
        LIMIT 1
        """
    )
    return float(df.iloc[0]["balance"]) if not df.empty else 0.0


def bank_balance_series() -> pd.DataFrame:
    if BACKEND == "bigquery":
        df = _run_sql(
            f"""
            SELECT tx_dt AS date,
                   COALESCE(balance, 0) AS balance
            FROM (
              SELECT {_bq_tx_date_expr("tx_date")} AS tx_dt,
                     balance
              FROM {_bq_table("bank_transactions")}
            )
            WHERE tx_dt IS NOT NULL
            ORDER BY tx_dt
            """
        )
        # BigQuery ya trae date como date/datetime convertible
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        return df.dropna(subset=["date"])

    df = _run_sql(
        """
        SELECT tx_date AS date,
               COALESCE(balance, 0) AS balance
        FROM bank_transactions
        ORDER BY tx_date
        """
    )
    df["date"] = pd.to_datetime(df["date"], errors="coerce", format="%Y-%m-%d")
    return df.dropna(subset=["date"])


def latest_bank_transactions(n: int = 10) -> pd.DataFrame:
    if BACKEND == "bigquery":
        return _run_sql(
            f"""
            SELECT FORMAT_DATE('%Y-%m-%d', tx_dt) AS date,
                   description,
                   debit,
                   credit,
                   balance
            FROM (
              SELECT {_bq_tx_date_expr("tx_date")} AS tx_dt,
                     description, debit, credit, balance
              FROM {_bq_table("bank_transactions")}
            )
            WHERE tx_dt IS NOT NULL
            ORDER BY tx_dt DESC
            LIMIT @n
            """,
            {"n": int(n)},
        )

    return _run_sql(
        """
        SELECT tx_date AS date,
               description,
               debit,
               credit,
               balance
        FROM bank_transactions
        ORDER BY tx_date DESC
        LIMIT :n
        """,
        {"n": int(n)},
    )
