from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from bizintel.warehouse.config import get_config

def get_backend() -> str:
    return get_config()["backend"]

def get_bq_dataset() -> str:
    return get_config()["bq_dataset"]

def get_sqlite_engine() -> Engine:
    sqlite_path = get_config()["sqlite_path"]

    # Para que funcione en Windows y Linux: sqlite:///ruta_relativa
    # (si fuera absoluta en Linux: sqlite:////abs/path.db)
    url = f"sqlite:///{sqlite_path}"
    return create_engine(url, future=True)
