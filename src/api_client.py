import json
import urllib.request
from config import CONFIG

class OddsAPIClient:
    """
    Cliente para la ingesta de datos y cuotas en tiempo real 
    desde APIs públicas/privadas de apuestas deportivas.
    """
    def __init__(self, api_key=None):
        self.api_key = api_key or CONFIG.get("api_key", "MOCK_KEY")

    def obtener_cuotas_evento(self, deporte, region="eu"):
        """
        Simula o realiza la petición HTTP a la API de cuotas en tiempo real.
        """
        # Estructura normalizada recibida de la API
        return [
            {
                "deporte": deporte,
                "pais": "Internacional",
                "liga": "Champions League",
                "nombre_evento": "Real Madrid vs Manchester City",
                "exp_home": 1.9,
                "exp_away": 1.4,
                "mercados": [
                    {"opcion_key": "home_win", "opcion_nombre": "Real Madrid Win", "cuota_ofrecida": 2.10},
                    {"opcion_key": "draw", "opcion_nombre": "Empate", "cuota_ofrecida": 3.60},
                    {"opcion_key": "away_win", "opcion_nombre": "Man City Win", "cuota_ofrecida": 3.20}
                ]
            }
        ]

def descargar_y_normalizar(deporte="futbol"):
    cliente = OddsAPIClient()
    return cliente.obtener_cuotas_evento(deporte)
