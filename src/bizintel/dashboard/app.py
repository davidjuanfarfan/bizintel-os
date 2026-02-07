# src/bizintel/dashboard/app.py
from __future__ import annotations

import os
import traceback

from dash import Dash, html, dcc, Input, Output, State
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from bizintel.warehouse.query import (
    dataset_target,
    total_revenue_paid,
    revenue_last_days,
    payments_series_last_days,
    latest_bank_balance,
    bank_balance_series,
    latest_bank_transactions,
)

APP_TITLE = "BizIntel OS Dashboard"
PORT = int(os.getenv("PORT", "8050"))

app = Dash(__name__)
server = app.server


def _kpi_card(title: str, value: str):
    return html.Div(
        [
            html.Div(title, style={"fontSize": "12px", "opacity": 0.7}),
            html.Div(value, style={"fontSize": "28px", "fontWeight": 700}),
        ],
        style={
            "background": "white",
            "borderRadius": "12px",
            "padding": "16px 18px",
            "boxShadow": "0 2px 10px rgba(0,0,0,0.06)",
            "minWidth": "240px",
        },
    )


def _fig_error(msg: str):
    return {
        "data": [],
        "layout": {
            "title": {"text": "Error", "x": 0.0},
            "annotations": [
                {
                    "text": msg,
                    "xref": "paper",
                    "yref": "paper",
                    "x": 0.0,
                    "y": 0.5,
                    "showarrow": False,
                    "font": {"size": 12},
                    "align": "left",
                }
            ],
            "height": 420,
        },
    }


def _answer_question(q: str) -> tuple[str, str]:
    qn = (q or "").strip().lower()

    if any(k in qn for k in ["saldo", "balance"]):
        # FIX: bank_transactions has tx_date, not date
        sql = "SELECT balance FROM bank_transactions ORDER BY tx_date DESC LIMIT 1;"
        val = latest_bank_balance()
        return f"Saldo (último balance): {val:.2f}", sql

    if any(k in qn for k in ["vendimos", "ventas", "revenue"]):
        sql = (
            "SELECT COALESCE(SUM(amount),0) AS value\n"
            "FROM payments\n"
            "WHERE status='paid'\n"
            "AND paid_at >= (last 7 days);"
        )
        val = revenue_last_days(7)
        return f"Revenue últimos 7 días (paid): {val:.2f} USD", sql

    return "No entendí. Prueba: '¿Cuánto vendimos esta semana?' o '¿Cuál es el saldo?'", "--"


def _table_figure(df: pd.DataFrame):
    df = df.copy()
    # avoid huge cells, ensure everything is string
    for c in df.columns:
        df[c] = df[c].astype(str)

    return go.Figure(
        data=[
            go.Table(
                header=dict(values=list(df.columns)),
                cells=dict(values=[df[c].tolist() for c in df.columns]),
            )
        ]
    )


app.layout = html.Div(
    [
        html.H2(APP_TITLE),
        html.Div(
            id="kpi_row",
            style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginBottom": "18px"},
        ),
        html.H3("Payments revenue"),
        html.Div(
            [
                html.Div("Mostrar últimos (días):"),
                dcc.Dropdown(
                    id="days_dd",
                    options=[{"label": str(x), "value": x} for x in [7, 14, 30, 60, 90]],
                    value=7,
                    clearable=False,
                    style={"width": "160px"},
                ),
            ],
            style={"display": "flex", "alignItems": "center", "gap": "10px", "marginBottom": "10px"},
        ),
        dcc.Graph(id="rev_graph", figure=_fig_error("Loading...")),
        html.Hr(style={"margin": "26px 0"}),

        html.H3("Bank balance over transactions (OCR)"),
        dcc.Graph(id="bank_graph", figure=_fig_error("Loading...")),
        html.Hr(style={"margin": "26px 0"}),

        html.H3("Últimos movimientos (OCR)"),
        dcc.Graph(id="tx_table", figure=_fig_error("Loading...")),
        html.Hr(style={"margin": "26px 0"}),

        html.H3("Pregúntale a tus datos"),
        dcc.Input(
            id="q_input",
            type="text",
            placeholder="Ej: ¿Cuánto vendimos esta semana? | ¿Cuál es el saldo?",
            style={"width": "100%", "padding": "10px"},
        ),
        html.Button("Preguntar", id="ask_btn", n_clicks=0, style={"marginTop": "10px"}),
        html.Div(id="qa_answer", style={"marginTop": "10px", "fontSize": "16px"}),
        html.Pre(
            id="qa_sql",
            style={
                "background": "#f6f6f6",
                "padding": "12px",
                "borderRadius": "8px",
                "marginTop": "10px",
                "whiteSpace": "pre-wrap",
            },
        ),

        html.Div(
            f"Dataset target: {dataset_target()}",
            style={"marginTop": "14px", "opacity": 0.7},
        ),

        dcc.Interval(id="tick", interval=10_000, n_intervals=0),
    ],
    style={"maxWidth": "1100px", "margin": "24px auto", "fontFamily": "Arial, sans-serif"},
)


@app.callback(
    Output("kpi_row", "children"),
    Output("rev_graph", "figure"),
    Output("bank_graph", "figure"),
    Output("tx_table", "figure"),
    Input("days_dd", "value"),
    Input("tick", "n_intervals"),
)
def refresh_all(days: int, _n: int):
    try:
        tr = total_revenue_paid()
        r7 = revenue_last_days(7)
        bal = latest_bank_balance()

        kpis = [
            _kpi_card("Total revenue (paid)", f"{tr:.2f} USD"),
            _kpi_card("Revenue last 7 days", f"{r7:.2f} USD"),
            _kpi_card("Latest bank balance", f"{bal:.2f}"),
        ]

        df_rev = payments_series_last_days(int(days))
        if df_rev is None or df_rev.empty:
            fig_rev = _fig_error("No hay datos de revenue para ese rango.")
        else:
            df_rev = df_rev.copy()
            df_rev["dt"] = pd.to_datetime(df_rev["dt"], errors="coerce")
            fig_rev = px.line(df_rev, x="dt", y="revenue", markers=True)
            fig_rev.update_layout(height=420, margin=dict(l=40, r=20, t=20, b=40))

        df_bank = bank_balance_series()
        if df_bank is None or df_bank.empty:
            fig_bank = _fig_error("No hay datos de bank_transactions.")
        else:
            # expects query to return `date` (tx_date AS date)
            df_bank = df_bank.copy()
            df_bank["date"] = pd.to_datetime(df_bank["date"], errors="coerce")
            df_bank = df_bank.dropna(subset=["date"])
            fig_bank = px.line(df_bank, x="date", y="balance", markers=True)
            fig_bank.update_layout(height=420, margin=dict(l=40, r=20, t=20, b=40))

        df_tx = latest_bank_transactions(10)
        if df_tx is None or df_tx.empty:
            fig_tx = _fig_error("No hay movimientos.")
        else:
            fig_tx = _table_figure(df_tx)
            fig_tx.update_layout(height=420, margin=dict(l=20, r=20, t=20, b=20))

        return kpis, fig_rev, fig_bank, fig_tx

    except Exception as e:
        msg = f"{type(e).__name__}: {e}\n\n{traceback.format_exc(limit=2)}"
        kpis = [
            _kpi_card("Total revenue (paid)", "ERROR"),
            _kpi_card("Revenue last 7 days", "ERROR"),
            _kpi_card("Latest bank balance", "ERROR"),
        ]
        return kpis, _fig_error(msg), _fig_error(msg), _fig_error(msg)


@app.callback(
    Output("qa_answer", "children"),
    Output("qa_sql", "children"),
    Input("ask_btn", "n_clicks"),
    State("q_input", "value"),
    prevent_initial_call=True,
)
def ask(n_clicks: int, q: str):
    try:
        ans, sql = _answer_question(q or "")
        return ans, sql
    except Exception as e:
        return f"ERROR: {e}", traceback.format_exc(limit=2)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=False)
