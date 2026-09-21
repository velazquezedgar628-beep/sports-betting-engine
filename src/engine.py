import json

def cargar_configuracion():
    """Carga los parámetros base de apuestas."""
    from config import CONFIG
    return CONFIG

def procesar_partido(equipo_local, equipo_visitante, cuota_local, cuota_visitante):
    """Calcula el valor estimado de una apuesta simple."""
    prob_local = 1 / cuota_local
    prob_visitante = 1 / cuota_visitante
    
    return {
        "partido": f"{equipo_local} vs {equipo_visitante}",
        "probabilidad_estimada_local": round(prob_local, 2),
        "probabilidad_estimada_visitante": round(prob_visitante, 2)
    }

if __name__ == "__main__":
    cfg = cargar_configuracion()
    print(f"Motor iniciado para deportes: {cfg['sports']}")
