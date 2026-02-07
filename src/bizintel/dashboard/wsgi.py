# src/bizintel/dashboard/wsgi.py
import os
from bizintel.dashboard.app import app as dash_app

# Dash expone un servidor Flask interno. Cloud Run lo necesita como "server"
server = dash_app.server

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    dash_app.run(host="0.0.0.0", port=port, debug=False)
