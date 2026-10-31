"""Configuración del motor. Las claves se leen del entorno, nunca de este archivo."""
import os

CONFIG = {
    "odds_api": {
        "base_url": "https://api.the-odds-api.com/v4",
        "api_key_env": "ODDS_API_KEY",
        "sport_key": os.getenv("ODDS_SPORT_KEY", "soccer_epl"),
        "region": os.getenv("ODDS_REGION", "eu"),
        "market": "h2h",
        "timeout_seconds": 15,
    },
    "risk_management": {
        # EV expresado como decimal: 0.02 equivale al 2%.
        "min_ev": 0.02,
        "kelly_fraction": 0.25,
        # Límite defensivo del stake mostrado; no es una recomendación personalizada.
        "max_stake_pct": 2.0,
    },
    "probability_source": (
        "consenso mediano de probabilidades sin margen de otros operadores; "
        "referencia de mercado, no pronóstico independiente"
    ),
}
