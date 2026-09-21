def calcular_valor_apuesta(probabilidad_estimada, cuota_ofrecida):
    """
    Calcula el valor esperado (Expected Value) de una apuesta.
    Si el EV es mayor a 0, representa una apuesta con valor positivo.
    """
    ev = (probabilidad_estimada * cuota_ofrecida) - 1
    return round(ev, 4)

def evaluar_partido(equipo_a, equipo_b, prob_a, cuota_a):
    ev_a = calcular_valor_apuesta(prob_a, cuota_a)
    es_rentable = ev_a > 0
    
    return {
        "partido": f"{equipo_a} vs {equipo_b}",
        "cuota": cuota_a,
        "ev": ev_a,
        "apostar": es_rentable
    }
