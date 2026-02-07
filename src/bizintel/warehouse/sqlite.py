from pathlib import Path
from sqlalchemy import create_engine

DB_PATH = Path("data") / "warehouse.db"

def get_engine():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{DB_PATH}")
