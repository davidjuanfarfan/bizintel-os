from bizintel.warehouse.bigquery import get_bq_client
from bizintel.warehouse.backend import bq_dataset

def main():
    client = get_bq_client()
    rows = list(client.query("SELECT 1 AS ok").result())
    print("BQ OK:", rows[0].ok)
    print("Dataset target:", bq_dataset())

if __name__ == "__main__":
    main()
