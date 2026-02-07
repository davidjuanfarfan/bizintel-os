# src/bizintel/warehouse/config.py
from __future__ import annotations

import os
from pathlib import Path


def _read_yaml(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {}

    try:
        import yaml  # type: ignore
    except Exception:
        # Si PyYAML no está instalado, seguimos solo con ENV/defaults
        return {}

    with p.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_config() -> dict:
    """
    Fuente de verdad de configuración.
    Prioridad: ENV > configs/app.yaml > defaults
    """
    file_cfg = _read_yaml(os.getenv("BIZINTEL_CONFIG", "configs/app.yaml"))

    backend = os.getenv("BIZINTEL_BACKEND", file_cfg.get("backend", "sqlite")).strip().lower()
    bq_dataset = os.getenv("BQ_DATASET", file_cfg.get("bq_dataset", "TU_PROJECT_ID.bizintel")).strip()
    sqlite_path = os.getenv("SQLITE_PATH", file_cfg.get("sqlite_path", "data/bizintel.db")).strip()

    return {"backend": backend, "bq_dataset": bq_dataset, "sqlite_path": sqlite_path}
