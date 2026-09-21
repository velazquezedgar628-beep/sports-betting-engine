from src.analytics import (
    estimar_probabilidades_poisson,
    estimar_probabilidad_elo,
    evaluar_mercado
)

def procesar_evento_universal(evento_data):
    deporte = evento_data.get("deporte", "").lower()
    pais = evento_data.get("pais", "Global")
    liga = evento_data.get("liga", "General")
    
    print(f"--- PROCESANDO EVENTO: {deporte.upper()} | {pais} - {liga} ---")
    
    probabilidades = {}
    if deporte in ["futbol", "baloncesto", "balonmano"]:
        exp_home = evento_data.get("exp_home", 1.5)
        exp_away = evento_data.get("exp_away", 1.0)
        poisson_res = estimar_probabilidades_poisson(exp_home, exp_away)
        probabilidades = poisson_res
    elif deporte in ["tenis", "mma_ufc", "esports", "beisbol"]:
        rating_a = evento_data.get("rating_a", 1500)
        rating_b = evento_data.get("rating_b", 1500)
        prob_a = estimar_probabilidad_elo(rating_a, rating_b)
        probabilidades["home_win"] = prob_a
        probabilidades["away_win"] = round(1 - prob_a, 4)
        
    mercados_evaluados = []
    for mercado in evento_data.get("mercados", []):
        opcion_key = mercado.get("opcion_key")
        prob_estimada = probabilidades.get(opcion_key, mercado.get("probabilidad_estimada", 0.50))
        
        resultado = evaluar_mercado(
            nombre_evento=evento_data.get("nombre_evento", "Evento"),
            opcion=mercado.get("opcion_nombre"),
            probabilidad_estimada=prob_estimada,
            cuota_ofrecida=mercado.get("cuota_ofrecida", 1.0)
        )
        mercados_evaluados.append(resultado)
        
        if resultado["es_rentable"]:
            print(f"✅ RENTABLE | {resultado['seleccion']} @ {resultado['cuota']} | Prob: {resultado['probabilidad_estimada']} | EV: {resultado['ev']} | Stake Kelly: {resultado['stake_recomendado_pct']}% del bankroll")
        else:
            print(f"❌ NO RENTABLE | {resultado['seleccion']} @ {resultado['cuota']} | EV: {resultado['ev']}")
            
    return mercados_evaluados
