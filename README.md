# BizIntel OS — BI Dashboard (BigQuery + OCR + Dash)

Proyecto tipo “trabajo real”: un mini sistema de BI en Python que:
- lee datos de negocio (payments/customers),
- extrae movimientos bancarios desde una imagen (OCR → CSV),
- consulta/carga todo en un warehouse (BigQuery / SQLite),
- y lo muestra en un dashboard web (Plotly Dash) con KPIs, gráficas y tabla.

## Qué muestra
- Total revenue (paid)
- Revenue últimos N días
- Último saldo bancario
- Serie de revenue por día
- Serie del saldo
- Últimos movimientos (OCR)

## Ejecutar (Windows PowerShell)

### BigQuery
```powershell
$env:PYTHONPATH="src"
$env:BIZINTEL_BACKEND="bigquery"
$env:BQ_DATASET="bizintel-os.bizintel"
$env:GOOGLE_CLOUD_PROJECT="bizintel-os"
python -m bizintel.dashboard.app
Abrir: http://127.0.0.1:8050

SQLite (local)
$env:PYTHONPATH="src"
$env:BIZINTEL_BACKEND="sqlite"
python src\bizintel\etl\run_pipeline.py
python -m bizintel.dashboard.app
Autor
Juan David Rodríguez Farfán


