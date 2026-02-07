import pandas as pd
from bizintel.warehouse.sqlite import get_engine

def revenue_last_7_days() -> float:
    sql = """
    SELECT COALESCE(SUM(amount), 0) AS revenue
    FROM payments
    WHERE status = 'paid'
      AND paid_at >= datetime('now', '-7 days');
    """
    engine = get_engine()
    df = pd.read_sql_query(sql, engine)
    return float(df.loc[0, "revenue"])
