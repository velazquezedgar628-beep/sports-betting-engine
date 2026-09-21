import json
import os

def cargar_datos_evento(ruta_archivo):
    """
    Carga de forma genérica los datos de cualquier evento, torneo o deporte 
    desde un archivo JSON.
    """
    if not os.path.exists(ruta_archivo):
        raise FileNotFoundError(f"No se encontró el archivo de datos en: {ruta_archivo}")
        
    with open(ruta_archivo, "r", encoding="utf-8") as f:
        datos = json.load(f)
        
    return datos

def normalizar_metricas(evento):
    """
    Estandariza métricas clave para que el motor estadístico pueda evaluar 
    cualquier deporte (fútbol, baloncesto, tenis, etc.) sin importar su formato.
    """
    deporte = evento.get("deporte", "desconocido")
    participantes = evento.get("participantes", [])
    
    return {
        "deporte": deporte,
        "liga": evento.get("liga", "general"),
        "pais": evento.get("pais", "global"),
        "participantes": participantes
    }
