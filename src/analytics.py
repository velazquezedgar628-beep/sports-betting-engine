def calcular_ev(probabilidad_estimada, cuota_ofrecida):
    """
    Calcula el Valor Esperado (EV) de cualquier mercado o evento.
    EV = (Probabilidad * Cuota) - 1
    """
    if cuota_ofrecida <= 1 or probabilidad_estimada <= 0:
        return 0.0
    
    ev = (probabilidad_estimada * cuota_ofrecida) - 1
    return round(ev, 4)

def evaluar_mercado(nombre_evento, opcion, probabilidad_estimada, cuota_ofrecida):
    """
    Evalúa una opción de apuesta para cualquier deporte, liga o país.
    """
    ev = calcular_ev(probabilidad_estimada, cuota_ofrecida)
    
    return {
        "evento": nombre_evento,
        "seleccion": opcion,
        "cuota": cuota_ofrecida,
        "probabilidad_estimada": probabilidad_estimada,
        "ev": ev,
        "es_rentable": ev > 0
    }
