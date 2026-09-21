CONFIG = {
    "engine_mode": "universal_projective",
    "supported_sports": {
        "futbol": {
            "markets": ["1X2", "over_under_goals", "handicap_asiatico", "ambos_marcan"],
            "leagues": "*"  # Permite cualquier país o liga del mundo
        },
        "baloncesto": {
            "markets": ["moneyline", "hándicap_puntos", "total_puntos"],
            "leagues": "*"
        },
        "tenis": {
            "markets": ["ganador_partido", "hándicap_sets", "total_juegos"],
            "leagues": "*"
        },
        "beisbol": {
            "markets": ["runline", "moneyline", "total_carreras"],
            "leagues": "*"
        },
        "mma_ufc": {
            "markets": ["ganador_combate", "metodo_victoria", "total_asaltos"],
            "leagues": "*"
        },
        "esports": {
            "markets": ["ganador_mapa", "hándicap_mapas", "primera_sangre"],
            "leagues": "*"
        }
    },
    "risk_management": {
        "min_ev": 0.02,        # Valor esperado mínimo positivo (2%)
        "kelly_criterion": True # Gestión de banca dinámica
    }
}
