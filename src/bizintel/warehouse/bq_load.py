import pandas as pd
from google.cloud import bigquery

from bizintel.warehouse.bigquery import get_bq_client, dataset_ref


def load_df(table: str, df: pd.DataFrame, write_disposition: str):
    client = get_bq_client()
    ds = dataset_ref()
    table_id = f"{ds}.{table}"

    job_config = bigquery.LoadJobConfig(
        write_disposition=write_disposition,
        autodetect=True,
    )
    job = client.load_table_from_dataframe(df, table_id, job_config=job_config)
    job.result()
    print("Loaded:", table_id, "rows:", len(df), "mode:", write_disposition)


def main():
    # customers
    df_c = pd.read_csv("data/customers.csv")
    df_c["created_at"] = pd.to_datetime(df_c["created_at"], errors="coerce")
    df_c = df_c.dropna(subset=["customer_id"])
    load_df("customers", df_c, write_disposition="WRITE_TRUNCATE")

    # payments
    df_p = pd.read_csv("data/payments.csv")
    df_p["paid_at"] = pd.to_datetime(df_p["paid_at"], errors="coerce")
    df_p = df_p.dropna(subset=["payment_id"])
    load_df("payments", df_p, write_disposition="WRITE_TRUNCATE")

    # bank tx (OCR)
    df_t = pd.read_csv("data/staging/transactions.csv")

    # limpia filas sin date/desc
    df_t["date"] = df_t["date"].astype(str).str.strip()
    df_t["description"] = df_t["description"].astype(str).str.strip()
    df_t = df_t[(df_t["date"] != "") & (df_t["description"] != "")]

    # normaliza números (si faltan -> 0)
    for c in ["debit", "credit", "balance"]:
        df_t[c] = pd.to_numeric(df_t.get(c), errors="coerce").fillna(0.0)

    # tx_id estable
    df_t["tx_id"] = (
        df_t["date"].astype(str) + "|" + df_t["description"].astype(str) + "|" +
        df_t["debit"].round(2).astype(str) + "|" + df_t["credit"].round(2).astype(str) + "|" + df_t["balance"].round(2).astype(str)
    )

    df_t = df_t.rename(columns={"date": "tx_date"})
    df_t = df_t[["tx_id", "tx_date", "description", "debit", "credit", "balance"]]

    load_df("bank_transactions", df_t, write_disposition="WRITE_TRUNCATE")


if __name__ == "__main__":
    main()
