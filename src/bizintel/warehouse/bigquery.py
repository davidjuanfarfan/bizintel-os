from __future__ import annotations

from google.cloud import bigquery
from bizintel.warehouse.config import get_config


def get_bq_client() -> bigquery.Client:
    cfg = get_config()
    project_id = cfg["bigquery"]["project_id"]
    return bigquery.Client(project=project_id)


def dataset_ref() -> str:
    cfg = get_config()
    return f"{cfg['bigquery']['project_id']}.{cfg['bigquery']['dataset']}"
