from src.data_loader import cargar_datos_evento, normalizar_metricas
from src.analytics import evaluar_mercado
from config import CONFIG

def procesar_evento_universal(evento_data):
    """
    Procesa un evento de cualquier deporte, país, liga o mercado.
    """
    deporte = evento_data.get("deporte", "").lower()
    pais = evento_data.get("pais", "Global")
    liga = evento_data.get("liga", "General")
    
    # Validar si el deporte está soportado en la configuración
    deportes_soportados = CONFIG.get("supported_sports", {})
    if deporte not in deportes_soportados:
        print(f"[ADVERTENCIA] Deporte '{deporte}' no registrado en config. Procesando con parámetros base.")
    
    print(f"--- PROCESANDO EVENTO: {deporte.upper()} | {pais} - {liga} ---")
    
    mercados_evaluados = []
    for mercado in evento_data.get("mercados", []):
        resultado = evaluar_mercado(
            nombre_evento=evento_data.get("nombre_evento", "Evento Desconocido"),
            opcion=mercado.get("opcion"),
            probabilidad_estimada=mercado.get("probabilidad_estimada", 0.0),
            cuota_ofrecida=mercado.get("cuota_ofrecida", 1.0)
        )
        mercados_evaluados.append(resultado)
        
        estado = "RENTABLE (EV+)" if resultado["es_rentable"] else "NO RENTABLE"
        print(f"Selección: {resultado['seleccion']} | Cuota: {resultado['cuota']} | EV: {resultado['ev']} -> {estado}")
        
    return mercados_evaluados

if __name__ == "__main__":
    # Prueba con evento multi-deporte (ej. Baloncesto / NBA)
    ejemplo_evento = {
        "deporte": "baloncesto",
        "pais": "USA",
        "liga": "NBA",
        "nombre_evento": "Lakers vs Celtics",
        "mercados": [
            {"opcion": "Lakers Win", "probabilidad_estimada": 0.55, "cuota_ofrecida": 1.95},
            {"opcion": "Over 220.5 Puntos", "probabilidad_estimada": 0.60, "cuota_ofrecida": 1.80}
        ]
    }
    procesar_evento_universal(ejemplo_evento)
