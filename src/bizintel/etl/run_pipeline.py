import os
import pandas as pd
from sqlalchemy import text

from bizintel.warehouse.sqlite import get_engine
from bizintel.warehouse.metadata import ensure_metadata_table, get_last_paid_at, set_last_paid_at

PAYMENTS_PATH = "data/payments.csv"
CUSTOMERS_PATH = "data/customers.csv"
TX_PATH = "data/staging/transactions.csv"

SOURCE_PAYMENTS = "payments_csv"
SOURCE_TX = "bank_tx_csv"


def ensure_tables(engine):
    with engine.begin() as conn:
        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS payments (
            payment_id TEXT PRIMARY KEY,
            customer_id TEXT,
            amount REAL,
            currency TEXT,
            status TEXT,
            paid_at TEXT,
            provider TEXT
        );
        """))
        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            name TEXT,
            email TEXT,
            created_at TEXT
        );
        """))
        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS bank_transactions (
            tx_id TEXT PRIMARY KEY,
            tx_date TEXT,
            description TEXT,
            debit REAL,
            credit REAL,
            balance REAL
        );
        """))


def reset_bank_transactions(engine):
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM bank_transactions;"))
    # resetea marcador
    set_last_paid_at(SOURCE_TX, "")


def load_customers(engine) -> int:
    df = pd.read_csv(CUSTOMERS_PATH, parse_dates=["created_at"])
    df["created_at"] = df["created_at"].dt.strftime("%Y-%m-%dT%H:%M:%S")

    inserted = 0
    rows = df.to_dict(orient="records")
    with engine.begin() as conn:
        for r in rows:
            res = conn.execute(
                text("""
                INSERT OR IGNORE INTO customers (customer_id, name, email, created_at)
                VALUES (:customer_id, :name, :email, :created_at);
                """),
                r,
            )
            inserted += int(res.rowcount or 0)
    return inserted


def incremental_load_payments(engine) -> int:
    df = pd.read_csv(PAYMENTS_PATH, parse_dates=["paid_at"])
    df["paid_at"] = df["paid_at"].dt.strftime("%Y-%m-%dT%H:%M:%S")

    last_paid_at = get_last_paid_at(SOURCE_PAYMENTS)
    if last_paid_at:
        cutoff = pd.to_datetime(last_paid_at)
        df_to_insert = df[pd.to_datetime(df["paid_at"]) > cutoff].copy()
    else:
        df_to_insert = df.copy()

    inserted = 0
    rows = df_to_insert.to_dict(orient="records")
    with engine.begin() as conn:
        for r in rows:
            res = conn.execute(
                text("""
                INSERT OR IGNORE INTO payments
                (payment_id, customer_id, amount, currency, status, paid_at, provider)
                VALUES
                (:payment_id, :customer_id, :amount, :currency, :status, :paid_at, :provider);
                """),
                r,
            )
            inserted += int(res.rowcount or 0)

    if inserted > 0 and not df_to_insert.empty:
        set_last_paid_at(SOURCE_PAYMENTS, df_to_insert["paid_at"].max())

    return inserted


def load_bank_tx_full(engine) -> int:
    if not pd.io.common.file_exists(TX_PATH):
        print("No bank transactions file yet:", TX_PATH)
        return 0

    df = pd.read_csv(TX_PATH)

    # Normaliza tipos
    for c in ["debit", "credit", "balance"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
        else:
            df[c] = 0.0

    # tx_id estable (date ISO + desc + montos)
    df["tx_id"] = (
        df["date"].astype(str) + "|" + df["description"].astype(str) + "|" +
        df["debit"].astype(str) + "|" + df["credit"].astype(str) + "|" + df["balance"].astype(str)
    )
    df["tx_date"] = df["date"].astype(str)  # ya debe venir YYYY-MM-DD

    inserted = 0
    rows = df.to_dict(orient="records")
    with engine.begin() as conn:
        for r in rows:
            res = conn.execute(
                text("""
                INSERT OR IGNORE INTO bank_transactions
                (tx_id, tx_date, description, debit, credit, balance)
                VALUES
                (:tx_id, :tx_date, :description, :debit, :credit, :balance);
                """),
                r,
            )
            inserted += int(res.rowcount or 0)

    set_last_paid_at(SOURCE_TX, "loaded_full")
    return inserted


def main():
    engine = get_engine()
    ensure_metadata_table()
    ensure_tables(engine)

    # Modo reset: limpia bank_transactions y recarga desde CSV
    if os.getenv("RESET_BANK_TX", "0") == "1":
        reset_bank_transactions(engine)

    ins_customers = load_customers(engine)
    ins_payments = incremental_load_payments(engine)
    ins_tx = load_bank_tx_full(engine)

    total_customers = pd.read_sql_query("SELECT COUNT(*) AS n FROM customers", engine).loc[0, "n"]
    total_payments = pd.read_sql_query("SELECT COUNT(*) AS n FROM payments", engine).loc[0, "n"]
    total_tx = pd.read_sql_query("SELECT COUNT(*) AS n FROM bank_transactions", engine).loc[0, "n"]

    print("ETL OK")
    print("Inserted customers:", int(ins_customers))
    print("Inserted payments:", int(ins_payments))
    print("Inserted bank tx:", int(ins_tx))
    print("Total customers:", int(total_customers))
    print("Total payments:", int(total_payments))
    print("Total bank tx:", int(total_tx))


if __name__ == "__main__":
    main()
