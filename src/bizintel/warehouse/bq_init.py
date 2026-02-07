from google.cloud import bigquery
from bizintel.warehouse.bigquery import get_bq_client, dataset_ref
from bizintel.warehouse.config import get_config


def main():
    cfg = get_config()
    project_id = cfg["bigquery"]["project_id"]
    dataset_id = cfg["bigquery"]["dataset"]

    client = get_bq_client()

    ds = bigquery.Dataset(f"{project_id}.{dataset_id}")
    ds.location = "US"  # simple para empezar
    client.create_dataset(ds, exists_ok=True)

    def create_table(table_name: str, schema_sql: str):
        full = f"{project_id}.{dataset_id}.{table_name}"
        client.query(schema_sql.format(full=full)).result()
        print("OK table:", full)

    create_table(
        "customers",
        """
        CREATE TABLE IF NOT EXISTS `{full}` (
          customer_id STRING,
          name STRING,
          email STRING,
          created_at TIMESTAMP
        );
        """,
    )

    create_table(
        "payments",
        """
        CREATE TABLE IF NOT EXISTS `{full}` (
          payment_id STRING,
          customer_id STRING,
          amount FLOAT64,
          currency STRING,
          status STRING,
          paid_at TIMESTAMP,
          provider STRING
        );
        """,
    )

    create_table(
        "bank_transactions",
        """
        CREATE TABLE IF NOT EXISTS `{full}` (
          tx_id STRING,
          tx_date STRING,
          description STRING,
          debit FLOAT64,
          credit FLOAT64,
          balance FLOAT64
        );
        """,
    )

    print("BigQuery init OK ->", dataset_ref())


if __name__ == "__main__":
    main()
