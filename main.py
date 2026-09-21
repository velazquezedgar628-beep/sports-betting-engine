from src.api_client import descargar_y_normalizar
from src.engine import procesar_evento_universal

def ejecucion_principal():
    print("Iniciando motor con ingesta de datos en tiempo real (API Client)...\n")
    
    # Ingesta desde API
    eventos_api = descargar_y_normalizar(deporte="futbol")
    
    for evento in eventos_api:
        procesar_evento_universal(evento)
        
    print("\nEjecución finalizada con éxito.")

if __name__ == "__main__":
    ejecucion_principal()
