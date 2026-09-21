from src.data_loader import cargar_datos_evento, normalizar_metricas
from src.analytics import (
    estimar_probabilidades_poisson,
    estimar_probabilidad_elo,
    evaluar_mercado
)
from config import CONFIG

def procesar_evento_universal(evento_data):
    deporte = evento_data.get("deporte", "").lower()
    pais = evento_data.get("pais", "Global")
    liga = evento_data.get("liga", "General")
    
    print(f"--- PROCESANDO EVENTO: {deporte.upper()} | {pais} - {liga} ---")
    
    # 1. Cálculo de probabilidades según el modelo correspondiente
    probabilidades = {}
    
    if deporte in ["futbol", "baloncesto", "balonmano"]:
        # Modelo Poisson basado en expectativa de goles/puntos
        exp_home = evento_data.get("exp_home", 1.5)
        exp_away = evento_data.get("exp_away", 1.0)
        poisson_res = estimar_probabilidades_poisson(exp_home, exp_away)
        probabilidades["home_win"] = poisson_res["home_win"]
        probabilidades["draw"] = poisson_res["draw"]
        probabilidades["away_win"] = poisson_res["away_win"]
        
    elif deporte in ["tenis", "mma_ufc", "esports", "beisbol"]:
        # Modelo Elo para enfrentamientos directos
        rating_a = evento_data.get("rating_a", 1500)
        rating_b = evento_data.get("rating_b", 1500)
        prob_a = estimar_probabilidad_elo(rating_a, rating_b)
        probabilidades["home_win"] = prob_a
        probabilidades["away_win"] = round(1 - prob_a, 4)
    else:
        # Probabilidades por defecto si no se especifica modelo
        probabilidades["home_win"] = 0.50
        probabilidades["away_win"] = 0.50

    # 2. Evaluación de mercados frente a las cuotas
    mercados_evaluados = []
    for mercado in evento_data.get("mercados", []):
        opcion = mercado.get("opcion_key") # ej: 'home_win', 'away_win'
        prob_estimada = probabilidades.get(opcion, mercado.get("probabilidad_estimada", 0.50))
        
        resultado = evaluar_mercado(
            nombre_evento=evento_data.get("nombre_evento", "Evento"),
            opcion=mercado.get("opcion_nombre"),
            probabilidad_estimada=prob_estimada,
            cuota_ofrecida=mercado.get("cuota_ofrecida", 1.0)
        )
        mercados_evaluados.append(resultado)
        
        estado = "RENTABLE (EV+)" if resultado["es_rentable"] else "NO RENTABLE"
        print(f"Selección: {resultado['seleccion']} | Cuota: {resultado['cuota']} | Prob. Calculada: {resultado['probabilidad_estimada']} | EV: {resultado['ev']} -> {estado}")
        
    return mercados_evaluados

if __name__ == "__main__":
    # Ejemplo 1: Fútbol con Poisson
    evento_futbol = {
        "deporte": "futbol",
        "pais": "Inglaterra",
        "liga": "Premier League",
        "nombre_evento": "Arsenal vs Chelsea",
        "exp_home": 1.8,
        "exp_away": 0.9,
        "mercados": [
            {"opcion_key": "home_win", "opcion_nombre": "Arsenal Win", "cuota_ofrecida": 1.95},
            {"opcion_key": "away_win", "opcion_nombre": "Chelsea Win", "cuota_ofrecida": 4.50}
        ]
    }
    procesar_evento_universal(evento_futbol)
